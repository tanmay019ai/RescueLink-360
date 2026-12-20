import { useRef, useState, useEffect } from "react";
export function usePhone(api: any, desk: any, refresh: any, error: any) {
  const pc = useRef<RTCPeerConnection | null>(null),
    speaker = useRef<HTMLAudioElement>(null),
    tone = useRef<AudioContext | null>(null);
  const [status, setStatus] = useState(""),
    [sound, enable] = useState(false);
  const call = desk?.voice,
    incoming = call && call.callee === desk.user.id && !call.answer && !status;
  const ring = () => {
    const ctx = tone.current;
    if (!ctx || ctx.state !== "running") return;
    for (let j = 0; j < 2; j++) {
      const osc = ctx.createOscillator(),
        gain = ctx.createGain();
      osc.frequency.value = j ? 880 : 660;
      osc.connect(gain);
      gain.connect(ctx.destination);
      gain.gain.value = 0.055;
      osc.start(ctx.currentTime + j * 0.22);
      osc.stop(ctx.currentTime + j * 0.22 + 0.16);
    }
  };
  function reset() {
    const p = pc.current;
    pc.current = null;
    p?.getSenders().forEach((s) => s.track?.stop());
    p?.close();
    if (speaker.current) speaker.current.srcObject = null;
    setStatus("");
  }
  async function end() {
    reset();
    if (call)
      try {
        await api("voice", { action: "end", token: call.token });
      } catch (e: any) {
        error(e.message);
      }
    refresh();
  }
  async function connect(target?: number, incident?: number) {
    try {
      if (!navigator.mediaDevices?.getUserMedia)
        throw Error("Microphone requires HTTPS or localhost.");
      setStatus("Waiting for microphone");
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: true,
        video: false,
      });
      const p = (pc.current = new RTCPeerConnection({ iceServers: [] }));
      stream.getTracks().forEach((t) => p.addTrack(t, stream));
      p.ontrack = (e) => {
        if (speaker.current) {
          speaker.current.srcObject = e.streams[0];
          speaker.current.play().catch(() => error("Tap play to hear audio"));
        }
      };
      p.onconnectionstatechange = () => {
        if (pc.current !== p) return;
        if (p.connectionState === "connected") setStatus("Connected");
        if (p.connectionState === "disconnected") setStatus("Reconnecting");
        if (p.connectionState === "failed")
          setStatus("Connection failed. End and retry on the same Wi-Fi.");
      };
      setStatus(target ? "Calling…" : "Connecting…");
      if (!target)
        await p.setRemoteDescription({ type: "offer", sdp: call.offer });
      await p.setLocalDescription(
        target ? await p.createOffer() : await p.createAnswer(),
      );
      await new Promise<void>((done) => {
        if (p.iceGatheringState === "complete") return done();
        const timer = setTimeout(done, 3500);
        p.onicegatheringstatechange = () => {
          if (p.iceGatheringState === "complete") {
            clearTimeout(timer);
            done();
          }
        };
      });
      if (pc.current !== p) return;
      await api("voice", {
        action: target ? "ring" : "answer",
        target,
        incident,
        token: call?.token,
        sdp: p.localDescription!.sdp,
      });
      refresh();
    } catch (e: any) {
      reset();
      error(e.message);
    }
  }
  useEffect(() => {
    if (!call) {
      reset();
      return;
    }
    const p = pc.current;
    if (call.answer && p && p.signalingState === "have-local-offer")
      p.setRemoteDescription({ type: "answer", sdp: call.answer }).catch((e) =>
        error(e.message),
      );
  }, [call?.token, call?.answer]);
  useEffect(() => {
    if (!call) return;
    const t = setInterval(() => refresh(), 4000);
    return () => clearInterval(t);
  }, [call?.token]);
  useEffect(() => {
    if (!incoming) return;
    ring();
    const t = setInterval(ring, 3000);
    return () => clearInterval(t);
  }, [incoming, sound]);
  useEffect(
    () => () => {
      reset();
      tone.current?.close();
    },
    [],
  );
  return {
    ring,
    connect,
    occupied: !!call || !!status,
    soundButton: (
      <button
        onClick={async () => {
          if (sound) {
            await tone.current?.suspend();
            enable(false);
            return;
          }
          tone.current ??= new AudioContext();
          await tone.current.resume();
          enable(true);
          ring();
        }}
      >
        {sound ? "Sound on" : "Enable sound"}
      </button>
    ),
    panel: (
      <div
        className="phoneBox"
        style={{ display: call || status ? "flex" : "none" }}
        role="status"
      >
        <b>
          {incoming
            ? "Incoming voice call · " + call.caller_name
            : status || "Calling in app"}
        </b>{" "}
        · #{call?.incident} · Training only
        <audio
          controls
          autoPlay
          ref={speaker}
          hidden={status !== "Connected"}
        />
        {incoming && <button onClick={() => connect()}>Answer</button>}{" "}
        <button className="light" onClick={end}>
          {incoming ? "Decline" : "End call"}
        </button>
      </div>
    ),
  };
}
