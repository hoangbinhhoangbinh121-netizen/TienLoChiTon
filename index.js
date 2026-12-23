/*
 * Khởi động bot Thái Sơ Đạo Giới (Python) trên hosting kiểu Node.js (Pterodactyl egg Node: `node index.js`).
 * Bot vẫn là Python: file này chỉ tìm Python ≥ 3.11, cài thư viện vào ./.pydeps (một lần, cài lại khi requirements.txt đổi)
 * rồi chạy `python main.py`. Nếu server không có Python, in hướng dẫn đổi sang server Python.
 * Không cần `npm install` (không dùng thư viện Node nào).
 */
"use strict";
const { spawnSync, spawn } = require("child_process");
const crypto = require("crypto");
const fs = require("fs");
const https = require("https");
const path = require("path");

const ROOT = __dirname;
const DEPS = path.join(ROOT, ".pydeps");
const MARK = path.join(DEPS, ".requirements.sha1");
const REQ = path.join(ROOT, "requirements.txt");
const log = (m) => console.log(`[thaiso] ${m}`);
// Tương thích Node cũ (12+): không dùng fs.rmSync / toán tử ??
function rm(p) {
  try {
    if (!fs.existsSync(p)) return;
    if (fs.statSync(p).isDirectory()) fs.rmdirSync(p, { recursive: true });
    else fs.unlinkSync(p);
  } catch (e) { /* bỏ qua */ }
}

function pyVersion(bin) {
  const r = spawnSync(bin, ["-c", "import sys;print('%d.%d' % sys.version_info[:2])"], { encoding: "utf8" });
  if (r.status !== 0 || !r.stdout) return null;
  const [maj, min] = r.stdout.trim().split(".").map(Number);
  return { bin, maj, min, text: r.stdout.trim() };
}

function findPython() {
  const cands = [process.env.PYTHON_BIN, "python3.13", "python3.12", "python3.11", "python3", "python"].filter(Boolean);
  let old = null;
  for (const c of cands) {
    const v = pyVersion(c);
    if (!v) continue;
    if (v.maj === 3 && v.min >= 11) return v;
    old = old || v;
  }
  return old ? { tooOld: old } : null;
}

function noPython(old) {
  console.error([
    "",
    "================================================================",
    old ? ` Python trên server là ${old.text}, bot cần Python 3.11 trở lên.`
        : " Server này là Node.js và KHÔNG có Python — bot Thái Sơ là bot Python.",
    " Cách sửa (chọn một):",
    "  1) Panel → Startup → Docker Image: chọn Python 3.12",
    "     (vd. ghcr.io/parkervcp/yolks:python_3.12) rồi Restart.",
    "  2) Không đổi được image: tạo server mới loại Python (egg Python / Discord.py)",
    "     hoặc nhờ nhà cung cấp hosting đổi sang Python. File chạy: main.py,",
    "     file thư viện: requirements.txt.",
    "================================================================",
    "",
  ].join("\n"));
  process.exit(1);
}

function run(bin, args, extraEnv = {}) {
  const r = spawnSync(bin, args, { cwd: ROOT, stdio: "inherit", env: Object.assign({}, process.env, extraEnv) });
  return r.status === 0;
}

function hasPip(py) {
  return spawnSync(py, ["-m", "pip", "--version"], { encoding: "utf8" }).status === 0;
}

function download(url, dest) {
  return new Promise((resolve, reject) => {
    https.get(url, (res) => {
      if (res.statusCode >= 300 && res.statusCode < 400 && res.headers.location) {
        return download(res.headers.location, dest).then(resolve, reject);
      }
      if (res.statusCode !== 200) return reject(new Error(`HTTP ${res.statusCode}`));
      const f = fs.createWriteStream(dest);
      res.pipe(f);
      f.on("finish", () => f.close(resolve));
    }).on("error", reject);
  });
}

async function ensurePip(py) {
  if (hasPip(py)) return;
  const pipEnv = { PIP_BREAK_SYSTEM_PACKAGES: "1" };
  log("Chưa có pip, thử ensurepip…");
  if (run(py, ["-m", "ensurepip", "--user"], pipEnv) && hasPip(py)) return;
  log("Tải get-pip.py…");
  const gp = path.join(ROOT, ".get-pip.py");
  await download("https://bootstrap.pypa.io/get-pip.py", gp);
  const ok = run(py, [gp, "--user", "--no-warn-script-location"], pipEnv);
  rm(gp);
  if (!ok || !hasPip(py)) throw new Error("Không cài được pip cho Python trên server.");
}

async function ensureDeps(py) {
  const want = crypto.createHash("sha1").update(fs.readFileSync(REQ)).update(py.text).digest("hex");
  if (fs.existsSync(MARK) && fs.readFileSync(MARK, "utf8").trim() === want) return;
  await ensurePip(py.bin);
  log("Cài thư viện Python vào .pydeps (lần đầu mất 1–3 phút)…");
  rm(DEPS);
  const ok = run(py.bin, ["-m", "pip", "install", "--no-cache-dir", "--upgrade", "--target", DEPS, "-r", REQ],
                 { PIP_BREAK_SYSTEM_PACKAGES: "1", PIP_DISABLE_PIP_VERSION_CHECK: "1" });
  if (!ok) throw new Error("pip install thất bại (xem log phía trên).");
  fs.writeFileSync(MARK, want);
}

async function main() {
  const py = findPython();
  if (!py || py.tooOld) noPython(py && py.tooOld);
  log(`Python ${py.text} (${py.bin})`);
  await ensureDeps(py);
  const env = Object.assign({}, process.env, { PYTHONUNBUFFERED: "1",
                PYTHONPATH: [DEPS, process.env.PYTHONPATH].filter(Boolean).join(path.delimiter) });
  const child = spawn(py.bin, ["main.py"], { cwd: ROOT, stdio: "inherit", env });
  for (const sig of ["SIGINT", "SIGTERM"]) process.on(sig, () => child.kill(sig));
  child.on("exit", (code, signal) => process.exit(signal ? 0 : (code == null ? 0 : code)));
}

main().catch((e) => {
  console.error(`[thaiso] Lỗi khởi động: ${e.message}`);
  process.exit(1);
});
