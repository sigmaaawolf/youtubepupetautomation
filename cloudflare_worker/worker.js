// Cloudflare Worker v3: 1-Tap Telegram Controller + Auto Drive Episode Watcher
// Handles:
//   - ⚡ ASTRA-VERSE (sigmaaawolf/youtubepupetautomation) -> YT / FB / IG
//   - 🏹 Neo-Kosala (ak47-me/neo-kosala-automation) -> FB / IG
//   - 🎭 2DFunnn (ak47-me/2d-fun-automation) -> IG (@2dfunnn)
//   - Cron trigger (every 15 min): detects newly added unposted Drive MP4s and sends 1-tap Telegram prompt

const REPOS = {
  astra: {
    label: "\u26a1 ASTRA-VERSE",
    owner: "sigmaaawolf",
    repo: "youtubepupetautomation",
    workflow: "daily_puppet.yml",
    folderId: "1gzPMRdyAOhMtC-pNDHHGAp_PNu_gX3zZ",
    platforms: ["youtube", "facebook", "instagram"],
  },
  neo: {
    label: "\ud83c\udff9 Neo-Kosala",
    owner: "ak47-me",
    repo: "neo-kosala-automation",
    workflow: "neo_kosala.yml",
    folderId: "1v5oYtTwZTeByUpusmrUECNvuZrIe-M_P",
    platforms: ["facebook", "instagram"],
  },
  fun: {
    label: "\ud83c\udfad 2DFunnn (@2dfunnn)",
    owner: "sigmaaawolf",
    repo: "2d-fun-automation",
    workflow: "two_dfun_ig.yml",
    folderId: "1fSh04uD0SvmSI8g9vuOUs89wToBkgDDw",
    platforms: ["instagram"],
  },
};

function decodeHtml(s) {
  return s
    .replace(/&amp;/g, "&")
    .replace(/&#39;/g, "'")
    .replace(/&quot;/g, '"')
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .trim();
}

function menuKeyboard() {
  return {
    inline_keyboard: [
      [
        { text: "\u26a1 ASTRA \u092a\u094b\u0938\u094d\u091f \u0911\u0932", callback_data: "post:astra:all" },
        { text: "\u25b6\ufe0f YT", callback_data: "post:astra:yt" },
        { text: "\ud83d\udcd8 FB", callback_data: "post:astra:fb" },
        { text: "\ud83d\udcf8 IG", callback_data: "post:astra:ig" },
      ],
      [
        { text: "\ud83c\udff9 Neo \u092a\u094b\u0938\u094d\u091f (FB+IG)", callback_data: "post:neo:all" },
        { text: "\ud83d\udcd8 FB", callback_data: "post:neo:fb" },
        { text: "\ud83d\udcf8 IG", callback_data: "post:neo:ig" },
      ],
      [
        { text: "\ud83c\udfad 2DFunnn IG \u092a\u094b\u0938\u094d\u091f (@2dfunnn)", callback_data: "post:fun:ig" },
      ],
      [
        { text: "\ud83d\udd0d \u0928\u092f\u093e \u0935\u0940\u0921\u093f\u092f\u094b \u0938\u094d\u0915\u0948\u0928", callback_data: "scan:all" },
        { text: "\ud83d\udcca \u0938\u092d\u0940 \u0915\u093e \u0938\u094d\u091f\u0947\u091f\u0938", callback_data: "status:all" },
      ],
    ],
  };
}

function episodeButtons(key) {
  if (key === "astra") {
    return {
      inline_keyboard: [
        [
          { text: "\ud83d\ude80 \u0939\u093e\u0901, \u0938\u092d\u0940 \u092a\u0930 \u092a\u094b\u0938\u094d\u091f \u0915\u0930\u094b", callback_data: "post:astra:all" },
          { text: "\ud83d\udcca \u0938\u094d\u091f\u0947\u091f\u0938", callback_data: "status:all" },
        ],
        [
          { text: "\u25b6\ufe0f YT", callback_data: "post:astra:yt" },
          { text: "\ud83d\udcd8 FB", callback_data: "post:astra:fb" },
          { text: "\ud83d\udcf8 IG", callback_data: "post:astra:ig" },
        ],
      ],
    };
  }
  if (key === "neo") {
    return {
      inline_keyboard: [
        [
          { text: "\ud83d\ude80 \u0939\u093e\u0901, FB+IG \u092a\u0930 \u092a\u094b\u0938\u094d\u091f \u0915\u0930\u094b", callback_data: "post:neo:all" },
          { text: "\ud83d\udcca \u0938\u094d\u091f\u0947\u091f\u0938", callback_data: "status:all" },
        ],
        [
          { text: "\ud83d\udcd8 FB", callback_data: "post:neo:fb" },
          { text: "\ud83d\udcf8 IG", callback_data: "post:neo:ig" },
        ],
      ],
    };
  }
  return {
    inline_keyboard: [
      [
        { text: "\ud83d\ude80 \u0939\u093e\u0901, Instagram \u092a\u0930 \u092a\u094b\u0938\u094d\u091f \u0915\u0930\u094b", callback_data: "post:fun:ig" },
        { text: "\ud83d\udcca \u0938\u094d\u091f\u0947\u091f\u0938", callback_data: "status:all" },
      ],
    ],
  };
}

function targetLabel(target) {
  if (target === "yt") return "YouTube";
  if (target === "fb") return "Facebook";
  if (target === "ig") return "Instagram";
  return "All Platforms";
}

function buildInputs(key, target) {
  if (key === "astra") {
    return {
      upload_to_youtube: target === "all" || target === "yt" ? "true" : "false",
      upload_to_facebook: target === "all" || target === "fb" ? "true" : "false",
      upload_to_instagram: target === "all" || target === "ig" ? "true" : "false",
    };
  }
  if (key === "fun") {
    return {
      upload_to_instagram: target === "all" || target === "ig" ? "true" : "false",
    };
  }
  return {
    upload_to_facebook: target === "all" || target === "fb" ? "true" : "false",
    upload_to_instagram: target === "all" || target === "ig" ? "true" : "false",
  };
}

async function tgCall(env, method, body) {
  const res = await fetch("https://api.telegram.org/bot" + env.BOT_TOKEN + "/" + method, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return res.json();
}

async function triggerGitHub(env, key, target) {
  const cfg = REPOS[key];
  const url = "https://api.github.com/repos/" + cfg.owner + "/" + cfg.repo + "/actions/workflows/" + cfg.workflow + "/dispatches";
  const inputs = buildInputs(key, target);
  const res = await fetch(url, {
    method: "POST",
    headers: {
      Authorization: "Bearer " + env.GH_TOKEN,
      Accept: "application/vnd.github+json",
      "User-Agent": "astra-rochak-telegram-worker",
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ ref: "main", inputs: inputs }),
  });
  return res.status;
}

async function getLatestRun(env, key) {
  const cfg = REPOS[key];
  const url = "https://api.github.com/repos/" + cfg.owner + "/" + cfg.repo + "/actions/runs?per_page=1";
  const res = await fetch(url, {
    headers: {
      Authorization: "Bearer " + env.GH_TOKEN,
      Accept: "application/vnd.github+json",
      "User-Agent": "astra-rochak-telegram-worker",
    },
  });
  if (!res.ok) return cfg.label + ": GitHub HTTP " + res.status;
  const data = await res.json();
  const r = data.workflow_runs && data.workflow_runs[0];
  if (!r) return cfg.label + ": \u0905\u092d\u0940 \u0915\u094b\u0908 \u0930\u0928 \u0928\u0939\u0940\u0902";
  const icon = r.conclusion === "success" ? "\u2705" : (r.status === "in_progress" || r.status === "queued" ? "\u23f3" : "\u274c");
  return icon + " " + cfg.label + " (#" + r.run_number + "): " + r.status + "/" + (r.conclusion || "running");
}

function encodeBase64Utf8(str) {
  const bytes = new TextEncoder().encode(str);
  let bin = "";
  for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
  return btoa(bin);
}

function decodeBase64Utf8(b64) {
  const bin = atob(b64.replace(/\s+/g, ""));
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return new TextDecoder().decode(bytes);
}

async function ghGetJson(env, cfg, path) {
  const url = "https://api.github.com/repos/" + cfg.owner + "/" + cfg.repo + "/contents/" + path;
  const res = await fetch(url, {
    headers: {
      Authorization: "Bearer " + env.GH_TOKEN,
      Accept: "application/vnd.github+json",
      "User-Agent": "astra-rochak-telegram-worker",
    },
  });
  if (res.status === 404) return { sha: null, data: {} };
  if (!res.ok) return { sha: null, data: {}, error: res.status };
  const body = await res.json();
  try {
    const parsed = JSON.parse(decodeBase64Utf8(body.content || ""));
    return { sha: body.sha, data: typeof parsed === "object" && parsed && !Array.isArray(parsed) ? parsed : {} };
  } catch (e) {
    return { sha: body.sha, data: {} };
  }
}

async function ghPutJson(env, cfg, path, obj, sha, message) {
  const url = "https://api.github.com/repos/" + cfg.owner + "/" + cfg.repo + "/contents/" + path;
  const payload = {
    message: message,
    content: encodeBase64Utf8(JSON.stringify(obj, null, 2) + "\n"),
    branch: "main",
  };
  if (sha) payload.sha = sha;
  await fetch(url, {
    method: "PUT",
    headers: {
      Authorization: "Bearer " + env.GH_TOKEN,
      Accept: "application/vnd.github+json",
      "User-Agent": "astra-rochak-telegram-worker",
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });
}

async function fetchDriveMp4s(folderId, scanSubfolders) {
  const url = "https://drive.google.com/embeddedfolderview?id=" + folderId + "#list";
  const res = await fetch(url, { headers: { "User-Agent": "Mozilla/5.0" } });
  if (!res.ok) return { ok: false, status: res.status, mp4s: [] };
  const htmlText = await res.text();
  const re = /id="entry-([a-zA-Z0-9_-]+)"[\s\S]*?href="([^"]+)"[\s\S]*?<div class="flip-entry-title">([^<]+)<\/div>/g;
  const seen = new Set();
  const mp4s = [];
  const subs = [];
  let m;
  while ((m = re.exec(htmlText)) !== null) {
    const id = m[1];
    const href = m[2];
    const name = decodeHtml(m[3]);
    if (seen.has(id)) continue;
    seen.add(id);
    if (href.includes("/folders/")) {
      if (scanSubfolders && /ep\s*\d+/i.test(name) && !name.toLowerCase().includes("[old")) subs.push(id);
    } else if (name.toLowerCase().endsWith(".mp4") && !name.toLowerCase().includes("[old")) {
      mp4s.push({ id: id, name: name });
    }
  }
  if (scanSubfolders) {
    for (let i = 0; i < Math.min(subs.length, 4); i++) {
      const subRes = await fetchDriveMp4s(subs[i], false);
      if (subRes.ok) {
        for (const item of subRes.mp4s) {
          if (!seen.has(item.id)) {
            seen.add(item.id);
            mp4s.push(item);
          }
        }
      }
    }
  }
  return { ok: true, status: 200, mp4s: mp4s };
}

async function scanAllSeries(env, notifyChatId) {
  const summaryLines = [];
  for (const key of Object.keys(REPOS)) {
    const cfg = REPOS[key];
    const drive = await fetchDriveMp4s(cfg.folderId, key === "fun");
    if (!drive.ok) {
      summaryLines.push("\u26a0\ufe0f " + cfg.label + ": Drive HTTP " + drive.status);
      continue;
    }
    const postedFile = await ghGetJson(env, cfg, "episodes/posted_drive_ids.json");
    const notifiedFile = await ghGetJson(env, cfg, "episodes/notified_drive_ids.json");
    const posted = postedFile.data || {};
    const notified = notifiedFile.data || {};
    let changed = false;
    let pendingCount = 0;

    for (const item of drive.mp4s) {
      const st = posted[item.id] || {};
      const missing = cfg.platforms.filter((p) => !st[p]);
      if (missing.length > 0) {
        pendingCount++;
        if (!notified[item.id] && notifyChatId) {
          const msg =
            "\ud83c\udfac \u0928\u092f\u093e \u090f\u092a\u093f\u0938\u094b\u0921 Drive \u092e\u0947\u0902 \u0924\u0948\u092f\u093e\u0930 \u0939\u0948!\n\n" +
            "\ud83d\udcfa \u0938\u0940\u0930\u0940\u091c\u093c: " + cfg.label + "\n" +
            "\ud83c\udf9e\ufe0f \u092b\u093e\u0907\u0932: " + item.name + "\n" +
            "\ud83d\udccc \u092c\u093e\u0915\u0940: " + missing.join(", ").toUpperCase() + "\n" +
            "\ud83d\udd17 Drive: https://drive.google.com/file/d/" + item.id + "/view\n\n" +
            "\u0915\u094d\u092f\u093e \u0906\u092a \u0907\u0938\u0947 \u0905\u092d\u0940 \u092a\u094b\u0938\u094d\u091f \u0915\u0930\u0928\u093e \u091a\u093e\u0939\u094b\u0917\u0947?";
          await tgCall(env, "sendMessage", {
            chat_id: notifyChatId,
            text: msg,
            disable_web_page_preview: true,
            reply_markup: episodeButtons(key),
          });
          notified[item.id] = { name: item.name, alerted_at: new Date().toISOString() };
          changed = true;
        }
      }
    }

    if (changed) {
      await ghPutJson(
        env,
        cfg,
        "episodes/notified_drive_ids.json",
        notified,
        notifiedFile.sha,
        "Record alerted episodes [skip ci]"
      );
    }
    summaryLines.push(
      (pendingCount > 0 ? "\ud83d\udfe1 " : "\u2705 ") +
        cfg.label +
        ": Drive " +
        drive.mp4s.length +
        " MP4 | \u092a\u0947\u0902\u0921\u093f\u0902\u0917 " +
        pendingCount
    );
  }
  return summaryLines;
}

export default {
  async fetch(request, env) {
    if (request.method === "GET") {
      return new Response("ASTRA-VERSE + Neo-Kosala + 2DFunnn Worker OK (v3 Watcher)", { status: 200 });
    }
    if (request.method !== "POST") {
      return new Response("Method Not Allowed", { status: 405 });
    }

    let update;
    try {
      update = await request.json();
    } catch (e) {
      return new Response("Bad JSON", { status: 400 });
    }

    try {
      const cb = update.callback_query;
      if (cb) {
        const fromChat = String((cb.message && cb.message.chat && cb.message.chat.id) || "");
        if (env.CHAT_ID && fromChat !== String(env.CHAT_ID)) {
          await tgCall(env, "answerCallbackQuery", { callback_query_id: cb.id, text: "Unauthorized chat", show_alert: true });
          return new Response("OK", { status: 200 });
        }

        const raw = cb.data || "";
        const parts = raw.split(":");
        const action = parts[0];
        const key = parts[1];
        const target = parts[2] || "all";

        if (action === "status") {
          await tgCall(env, "answerCallbackQuery", { callback_query_id: cb.id, text: "\u0938\u094d\u091f\u0947\u091f\u0938 \u091a\u0947\u0915 \u0939\u094b \u0930\u0939\u093e \u0939\u0948..." });
          const [sAstra, sNeo, sFun] = await Promise.all([
            getLatestRun(env, "astra"),
            getLatestRun(env, "neo"),
            getLatestRun(env, "fun"),
          ]);
          await tgCall(env, "sendMessage", {
            chat_id: fromChat,
            text: "\ud83d\udcca \u0924\u0940\u0928\u094b\u0902 \u0938\u0940\u0930\u0940\u091c\u093c \u0915\u093e \u0932\u093e\u0907\u0935 \u0938\u094d\u091f\u0947\u091f\u0938:\n\n" + sAstra + "\n" + sNeo + "\n" + sFun,
            reply_markup: menuKeyboard(),
          });
          return new Response("OK", { status: 200 });
        }

        if (action === "scan") {
          await tgCall(env, "answerCallbackQuery", { callback_query_id: cb.id, text: "Google Drive \u0938\u094d\u0915\u0948\u0928 \u0939\u094b \u0930\u0939\u093e \u0939\u0948..." });
          const lines = await scanAllSeries(env, fromChat);
          await tgCall(env, "sendMessage", {
            chat_id: fromChat,
            text: "\ud83d\udd0d Drive \u0938\u094d\u0915\u0948\u0928 \u0930\u093f\u092a\u094b\u0930\u094d\u091f:\n\n" + lines.join("\n"),
            reply_markup: menuKeyboard(),
          });
          return new Response("OK", { status: 200 });
        }

        if ((action === "post" || action === "run") && REPOS[key]) {
          await tgCall(env, "answerCallbackQuery", {
            callback_query_id: cb.id,
            text: "\ud83d\ude80 " + REPOS[key].label + " (" + targetLabel(target) + ") \u0936\u0941\u0930\u0942 \u0915\u0930 \u0930\u0939\u093e \u0939\u0942\u0901...",
          });
          const status = await triggerGitHub(env, key, target);
          if (status === 204) {
            await tgCall(env, "sendMessage", {
              chat_id: fromChat,
              text: "\u2705 " + REPOS[key].label + " -> [" + targetLabel(target) + "] \u091f\u094d\u0930\u093f\u0917\u0930 \u0939\u094b \u0917\u092f\u093e! 1-2 \u092e\u093f\u0928\u091f \u092e\u0947\u0902 \u0932\u093e\u0907\u0935 \u0932\u093f\u0902\u0915 \u092f\u0939\u0940\u0902 \u0906 \u091c\u093e\u090f\u0917\u093e\u0964",
              reply_markup: menuKeyboard(),
            });
          } else {
            await tgCall(env, "sendMessage", {
              chat_id: fromChat,
              text: "\u274c GitHub trigger error (HTTP " + status + ") for " + REPOS[key].label,
              reply_markup: menuKeyboard(),
            });
          }
          return new Response("OK", { status: 200 });
        }

        await tgCall(env, "answerCallbackQuery", { callback_query_id: cb.id, text: "Menu ready" });
        return new Response("OK", { status: 200 });
      }

      const msg = update.message;
      if (msg && msg.text) {
        const chatId = String(msg.chat.id);
        if (env.CHAT_ID && chatId !== String(env.CHAT_ID)) {
          return new Response("OK", { status: 200 });
        }
        const txt = msg.text.trim().toLowerCase();
        if (txt.startsWith("/start") || txt.startsWith("/menu") || txt === "menu" || txt === "status") {
          const [sAstra, sNeo, sFun] = await Promise.all([
            getLatestRun(env, "astra"),
            getLatestRun(env, "neo"),
            getLatestRun(env, "fun"),
          ]);
          await tgCall(env, "sendMessage", {
            chat_id: chatId,
            text:
              "\ud83c\udfac 1-\u091f\u0948\u092a \u0915\u0902\u091f\u094d\u0930\u094b\u0932 \u092a\u0948\u0928\u0932 (v3)\n\n" +
              sAstra + "\n" + sNeo + "\n" + sFun + "\n\n" +
              "\u0928\u0940\u091a\u0947 \u0915\u093f\u0938\u0940 \u092d\u0940 \u092c\u091f\u0928 \u092a\u0930 \u091f\u0948\u092a \u0915\u0930\u0947\u0902:",
            reply_markup: menuKeyboard(),
          });
        } else if (txt.startsWith("/scan")) {
          const lines = await scanAllSeries(env, chatId);
          await tgCall(env, "sendMessage", {
            chat_id: chatId,
            text: "\ud83d\udd0d Drive \u0938\u094d\u0915\u0948\u0928:\n" + lines.join("\n"),
            reply_markup: menuKeyboard(),
          });
        }
      }
    } catch (err) {
      // keep 200 for Telegram webhook stability
    }
    return new Response("OK", { status: 200 });
  },

  async scheduled(event, env, ctx) {
    if (!env.CHAT_ID || !env.BOT_TOKEN || !env.GH_TOKEN) return;
    ctx.waitUntil(scanAllSeries(env, String(env.CHAT_ID)));
  },
};
