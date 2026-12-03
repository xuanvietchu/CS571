import { copyFile, mkdir } from "node:fs/promises";
import { build } from "esbuild";

await mkdir("dist", { recursive: true });
await build({
  entryPoints: ["src/index.js"],
  bundle: true,
  format: "iife",
  target: "es2020",
  outfile: "dist/index.js",
});
await copyFile("src/index.html", "dist/index.html");
