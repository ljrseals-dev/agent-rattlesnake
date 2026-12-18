self.addEventListener("install", (e) => e.waitUntil(self.skipWaiting()));
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (url.hostname !== "flash.local") return;
  event.respondWith(serve(event.request, url.pathname));
});

async function serve(request, pathname) {
  try {
    const root = await navigator.storage.getDirectory();
    const parts = pathname.split("/").filter(Boolean);
    let dir = await root.getDirectoryHandle("flash");
    for (const s of parts.slice(0, -1)) dir = await dir.getDirectoryHandle(s);
    const name = parts[parts.length - 1];

    if (!name) {
      const entries = [];
      for await (const [n, h] of dir.entries()) {
        entries.push({ name: n, kind: h.kind });
      }
      return json({ path: pathname, entries });
    }

    let fh;
    try {
      fh = await dir.getFileHandle(name);
    } catch {
      return new Response("not found", { status: 404 });
    }
    const file = await fh.getFile();

    // Range support for media / streaming
    const range = request.headers.get("range");
    if (range) {
      const m = /bytes=(\d+)-(\d*)/.exec(range);
      if (m) {
        const start = parseInt(m[1], 10);
        const end = m[2] ? parseInt(m[2], 10) : file.size - 1;
        const slice = file.slice(start, end + 1);
        return new Response(slice, {
          status: 206,
          headers: {
            "content-type": file.type || "application/octet-stream",
            "content-range": `bytes ${start}-${end}/${file.size}`,
            "accept-ranges": "bytes",
          },
        });
      }
    }

    return new Response(file, {
      headers: {
        "content-type": file.type || "application/octet-stream",
        "accept-ranges": "bytes",
      },
    });
  } catch (e) {
    return json({ error: String(e) }, 500);
  }
}

function json(obj, status = 200) {
  return new Response(JSON.stringify(obj), {
    status,
    headers: { "content-type": "application/json" },
  });
}
