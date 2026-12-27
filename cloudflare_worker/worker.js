/**
 * Cloudflare Worker: 1-Tap In-Telegram Controller for ASTRA-VERSE & Neo-Kosala
 * Supports BOTH "Post All" AND individual platform buttons (YT / FB / IG).
 * Pure ASCII-escaped strings for safe Monaco copy-paste.
 */
const REPOS = {
  astra: {
    label: "\u26a1 ASTRA-VERSE",
    owner: "sigmaaawolf",
    repo: "youtubepupetautomation",
    workflow: "daily_puppet.yml",
  },
  neo: {
    label: "\ud83c\udff9 Neo-Kosala",
    owner: "ak47-me",
    repo: "neo-kosala-automation",
    workflow: "neo_kosala.yml",
  },
};

function menuKeyboard() {
  return {
    inline_keyboard: [
      [{ text: "\ud83d\ude80 ASTRA-VERSE (\u0938\u092c: YT+FB+IG)", callback_data: "run:astra:all" }],
      [
        { text: "\u25b6\ufe0f \u0938\u093f\u0930\u094d\u092b\u093c YT", callback_data: "run:astra:yt" },
        { text: "\ud83d\udcd8 \u0938\u093f\u0930\u094d\u092b\u093c FB", callback_data: "run:astra:fb" },
        { text: "\ud83d\udcf8 \u0938\u093f\u0930\u094d\u092b\u093c IG", callback_data: "run:astra:ig" },
      ],
      [{ text: "\ud83d\ude80 Neo-Kosala (\u0926\u094b\u0928\u094b\u0902: FB+IG)", callback_data: "run:neo:all" }],
      [
        { text: "\ud83d\udcd8 \u0938\u093f\u0930\u094d\u092b\u093c FB", callback_data: "run:neo:fb" },
        { text: "\ud83d\udcf8 \u0938\u093f\u0930\u094d\u092b\u093c IG", callback_data: "run:neo:ig" },
      ],
      [{ text: "\ud83d\udcca \u0938\u094d\u091f\u0947\u091f\u0938 \u091a\u0947\u0915 \u0915\u0930\u094b", callback_data: "status:all" }],
    ],
  };
}

function buildInputs(key, target) {
  if (key === "astra") {
    return {
      upload_to_youtube: (target === "all" || target === "yt") ? "true" : "false",
      upload_to_facebook: (target === "all" || target === "fb") ? "true" : "false",
      upload_to_instagram: (target === "all" || target === "ig") ? "true" : "false",
    };
  }
  return {
    upload_to_facebook: (target === "all" || target === "fb") ? "true" : "false",
    upload_to_instagram: (target === "all" || target === "ig") ? "true" : "false",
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
  if (!r) return cfg.label + ": no runs";
  const icon = r.conclusion === "success" ? "\u2705" : (r.status === "in_progress" || r.status === "queued" ? "\u23f3" : "\u274c");
  return icon + " " + cfg.label + " (#" + r.run_number + "): " + r.status + "/" + (r.conclusion || "running");
}

export default {
  async fetch(request, env) {
    if (request.method === "GET") {
      return new Response("ASTRA-VERSE & Neo-Kosala Telegram Worker OK (Per-Platform v2)", { status: 200 });
    }
    if (request.method !== "POST") {
      return new Response("Method Not Allowed", { status: 405 });
    }
    const update = await request.json().catch(() => null);
    if (!update) return new Response("OK", { status: 200 });

    const allowedChat = String(env.CHAT_ID || "").trim();

    if (update.callback_query) {
      const cb = update.callback_query;
      const chatId = String((cb.message && cb.message.chat && cb.message.chat.id) || "");
      if (allowedChat && chatId !== allowedChat) return new Response("OK", { status: 200 });
      const data = cb.data || "";
      if (data.indexOf("run:") === 0) {
        const parts = data.split(":");
        const key = parts[1];
        const target = parts[2] || "all";
        if (REPOS[key]) {
          const status = await triggerGitHub(env, key, target);
          const tag = target.toUpperCase();
          if (status === 204 || status === 200) {
            await tgCall(env, "answerCallbackQuery", {
              callback_query_id: cb.id,
              text: REPOS[key].label + " [" + tag + "] \u0936\u0941\u0930\u0942 \u0939\u094b \u0917\u092f\u093e!",
            });
            await tgCall(env, "sendMessage", {
              chat_id: chatId,
              text: "\ud83d\ude80 " + REPOS[key].label + " (" + tag + ") \u092a\u094b\u0938\u094d\u091f\u093f\u0902\u0917 \u0905\u092d\u0940 \u0936\u0941\u0930\u0942 \u0915\u0930 \u0926\u0940 \u0917\u0908 \u0939\u0948!\n\n\u0906\u092a\u0915\u093e \u092b\u093c\u094b\u0928 \u0921\u0947\u091f\u093e \u0916\u0930\u094d\u091a \u0928\u0939\u0940\u0902 \u0939\u094b\u0917\u093e \u2014 1-2 \u092e\u093f\u0928\u091f \u092e\u0947\u0902 \u092f\u0939\u0940\u0902 \u0932\u093e\u0907\u0935 \u0932\u093f\u0902\u0915 \u0906 \u091c\u093e\u090f\u0917\u093e!",
              reply_markup: menuKeyboard(),
            });
          } else {
            await tgCall(env, "answerCallbackQuery", {
              callback_query_id: cb.id,
              text: "GitHub Error HTTP " + status,
              show_alert: true,
            });
          }
        }
      } else if (data === "status:all") {
        const resps = await Promise.all([getLatestRun(env, "astra"), getLatestRun(env, "neo")]);
        await tgCall(env, "answerCallbackQuery", { callback_query_id: cb.id, text: "\u0938\u094d\u091f\u0947\u091f\u0938 \u0905\u092a\u0921\u0947\u091f!" });
        await tgCall(env, "sendMessage", {
          chat_id: chatId,
          text: "\ud83d\udcca \u0924\u093e\u091c\u093c\u093e \u0938\u094d\u091f\u0947\u091f\u0938:\n\n" + resps[0] + "\n" + resps[1],
          reply_markup: menuKeyboard(),
        });
      }
      return new Response("OK", { status: 200 });
    }

    const msg = update.message;
    if (msg && (!allowedChat || String(msg.chat.id) === allowedChat)) {
      await tgCall(env, "sendMessage", {
        chat_id: msg.chat.id,
        text: "\ud83c\udf9b\ufe0f 1-\u091f\u0948\u092a \u0915\u0902\u091f\u094d\u0930\u094b\u0932 \u092a\u0948\u0928\u0932\n\n\u0938\u092c \u092a\u0930 \u090f\u0915 \u0938\u093e\u0925 \u092f\u093e \u0905\u0932\u0917-\u0905\u0932\u0917 (YT / FB / IG) \u0915\u093f\u0938\u0940 \u092d\u0940 \u092c\u091f\u0928 \u092a\u0930 \u0926\u092c\u093e\u090f\u0901:",
        reply_markup: menuKeyboard(),
      });
    }
    return new Response("OK", { status: 200 });
  },
};
