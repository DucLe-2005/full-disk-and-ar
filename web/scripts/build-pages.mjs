import { spawnSync } from "node:child_process";
import { cp, mkdir, mkdtemp, rm, symlink, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const web = fileURLToPath(new URL("../", import.meta.url));
const pages = fileURLToPath(new URL("../../web-pages/", import.meta.url));
const stage = await mkdtemp(join(tmpdir(), "flare-pages-"));
const output = join(pages, "out");

try {
  for (const path of ["components", "types", "lib/constants.ts", "lib/formatters.ts",
    "lib/artifacts.ts", "app/layout.tsx", "app/globals.css", "app/icon.svg", "tsconfig.json",
    "package.json", "package-lock.json"]) {
    await cp(join(web, path), join(stage, path), { recursive: true });
  }
  await cp(join(pages, "app"), join(stage, "app"), { recursive: true });
  await cp(join(pages, "next.config.mjs"), join(stage, "next.config.mjs"));
  await symlink(join(web, "node_modules"), join(stage, "node_modules"), "junction");
  await mkdir(join(stage, "public", "data"), { recursive: true });
  await writeFile(join(stage, "public", "data", "index.json"), '{"items":[]}\n');
  await writeFile(join(stage, "public", ".nojekyll"), "");

  const result = spawnSync(process.execPath, [join(web, "node_modules/next/dist/bin/next"), "build", "--webpack"], {
    cwd: stage,
    stdio: "inherit"
  });
  if (result.error) throw result.error;
  if (result.status !== 0) throw new Error("GitHub Pages build failed");

  await rm(output, { recursive: true, force: true });
  await cp(join(stage, "out"), output, { recursive: true });
} finally {
  await rm(stage, { recursive: true, force: true });
}
