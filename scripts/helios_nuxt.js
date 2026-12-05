// Czyta HTML strony repertuaru Helios ze stdin i wypisuje na stdout JSON ze stanu "repertoire" (window.__NUXT__).
const chunks = [];
process.stdin.on("data", (c) => chunks.push(c));
process.stdin.on("end", () => {
  const html = Buffer.concat(chunks).toString("utf8");
  const m = html.match(/<script>(window\.__NUXT__=.*?)<\/script>/s);
  if (!m) { console.error("Brak window.__NUXT__"); process.exit(2); }
  const fn = new Function("window", m[1] + ";return window.__NUXT__");
  const nuxt = fn({});
  const r = nuxt.state.repertoire;
  process.stdout.write(JSON.stringify({ list: r.list, screenings: r.screenings }));
});
