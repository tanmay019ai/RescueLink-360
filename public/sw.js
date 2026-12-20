self.addEventListener("fetch", (event) => {
  if (event.request.mode === "navigate")
    event.respondWith(
      fetch(event.request).catch(
        () =>
          new Response(
            "Offline. Reconnect to access RescueLink. No reports have been sent.",
            { headers: { "Content-Type": "text/plain" } },
          ),
      ),
    );
});
