// A real Postgres for local work and tests, no Docker needed. Run: npm start --prefix devdb
import EmbeddedPostgres from "embedded-postgres";
import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";

const databaseDir = fileURLToPath(new URL("./data", import.meta.url));
const pg = new EmbeddedPostgres({
  databaseDir, user: "twiggy", password: "twiggy", port: 54329, persistent: true,
  initdbFlags: ["--encoding=UTF8", "--locale=C"],
});
const fresh = !existsSync(databaseDir + "/PG_VERSION");
if (fresh) await pg.initialise();
await pg.start();
if (fresh) { await pg.createDatabase("twiggy"); await pg.createDatabase("twiggy_test"); }
console.log("READY postgresql://twiggy:twiggy@127.0.0.1:54329/twiggy");
process.on("SIGINT", async () => { await pg.stop(); process.exit(0); });
