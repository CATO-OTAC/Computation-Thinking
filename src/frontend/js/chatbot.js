(function () {
  const API_URL = "/api/chat";
  const SESSION_KEY = "travel_chat_session_id";

  function getSessionId() {
    let sid = sessionStorage.getItem(SESSION_KEY);
    if (!sid) {
      sid = "sess_" + Math.random().toString(36).slice(2, 10);
      sessionStorage.setItem(SESSION_KEY, sid);
    }
    return sid;
  }

  function getPageContext() {
    const ctx = {};
    const destEl = document.getElementById("qp-dest");
    const daysEl = document.getElementById("qp-days");
    const partyEl = document.getElementById("qp-party");
    const budgetEl = document.getElementById("qp-budget");

    if (destEl && destEl.value && !destEl.value.includes("+")) {
      ctx.city = destEl.value;
    }
    if (daysEl && daysEl.value) {
      ctx.days = parseInt(daysEl.value, 10);
    }
    if (partyEl && partyEl.value) {
      ctx.party_size = parseInt(partyEl.value, 10);
    }
    if (budgetEl && budgetEl.value) {
      ctx.budget = parseInt(budgetEl.value, 10);
    }
    return ctx;
  }

  function renderRichText(container, text) {
    const lines = String(text || "").split("\n");
    lines.forEach((line, index) => {
      if (index > 0) {
        container.appendChild(document.createElement("br"));
      }
      // Hỗ trợ định dạng **in đậm** và *in nghiêng* an toàn (không dùng innerHTML cho text người dùng)
      const parts = line.split(/(\*\*[^*]+\*\*|\*[^*]+\*)/g);
      parts.forEach((part) => {
        if (!part) return;
        if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
          const strong = document.createElement("strong");
          strong.textContent = part.slice(2, -2);
          container.appendChild(strong);
        } else if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
          const em = document.createElement("em");
          em.textContent = part.slice(1, -1);
          container.appendChild(em);
        } else {
          container.appendChild(document.createTextNode(part));
        }
      });
    });
  }

  function createWidget() {
    const sessionId = getSessionId();

    const fab = document.createElement("button");
    fab.className = "travel-chat-fab";
    fab.type = "button";
    fab.textContent = "Hỏi đáp du lịch";

    const panel = document.createElement("div");
    panel.className = "travel-chat-panel";
    panel.innerHTML = `
      <div class="travel-chat-header">
        <span>Trợ lý du lịch thông minh</span>
        <button type="button" id="travelChatClose" style="background:none;border:none;color:#fff;font-size:18px;cursor:pointer;" aria-label="Đóng">×</button>
      </div>
      <div class="travel-chat-messages" id="travelChatMessages"></div>
      <div class="travel-chat-suggestions" id="travelChatSuggestions"></div>
      <form class="travel-chat-form" id="travelChatForm">
        <input type="text" id="travelChatInput" placeholder="Hỏi lịch trình, ngân sách, ngày mưa..." autocomplete="off" />
        <button type="submit">Gửi</button>
      </form>
    `;

    document.body.appendChild(fab);
    document.body.appendChild(panel);

    const footer = document.querySelector(".app-footer");
    if (footer) {
      let framePending = false;
      const updateFooterOffset = () => {
        framePending = false;
        const offset = Math.max(0, Math.ceil(window.innerHeight - footer.getBoundingClientRect().top));
        fab.style.setProperty("--travel-chat-footer-offset", offset + "px");
        panel.style.setProperty("--travel-chat-footer-offset", offset + "px");
      };
      const scheduleFooterUpdate = () => {
        if (framePending) return;
        framePending = true;
        window.requestAnimationFrame(updateFooterOffset);
      };
      window.addEventListener("scroll", scheduleFooterUpdate, { passive: true });
      window.addEventListener("resize", scheduleFooterUpdate);
      if (typeof ResizeObserver !== "undefined") {
        const observer = new ResizeObserver(scheduleFooterUpdate);
        observer.observe(document.body);
        observer.observe(footer);
      }
      updateFooterOffset();
    }

    const messagesEl = panel.querySelector("#travelChatMessages");
    const suggestionsEl = panel.querySelector("#travelChatSuggestions");
    const formEl = panel.querySelector("#travelChatForm");
    const inputEl = panel.querySelector("#travelChatInput");
    const closeBtn = panel.querySelector("#travelChatClose");
    const submitBtn = formEl.querySelector("button[type='submit']");

    function appendMessage(role, text) {
      const div = document.createElement("div");
      div.className = `travel-chat-msg ${role}`;
      renderRichText(div, text);
      messagesEl.appendChild(div);
      messagesEl.scrollTop = messagesEl.scrollHeight;
      return div;
    }

    function renderSuggestions(items = []) {
      suggestionsEl.innerHTML = "";
      items.forEach((label) => {
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = "travel-chat-chip";
        chip.textContent = label;
        chip.addEventListener("click", () => sendMessage(label));
        suggestionsEl.appendChild(chip);
      });
    }

    async function sendMessage(text) {
      const clean = (text || "").trim();
      if (!clean) return;
      appendMessage("user", clean);
      inputEl.value = "";
      submitBtn.disabled = true;

      const typingBubble = appendMessage("bot", "Đang suy nghĩ...");

      try {
        const res = await fetch(API_URL, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            message: clean,
            session_id: sessionId,
            context: getPageContext(),
          }),
        });
        const data = await res.json();
        typingBubble.remove();
        appendMessage("bot", data.reply || "Mình chưa có câu trả lời phù hợp.");
        renderSuggestions(data.suggestions || []);
      } catch (err) {
        typingBubble.remove();
        appendMessage("bot", "Hiện chưa kết nối được tới máy chủ hỏi đáp.");
      } finally {
        submitBtn.disabled = false;
        inputEl.focus();
      }
    }

    fab.addEventListener("click", () => {
      panel.classList.toggle("open");
      if (panel.classList.contains("open") && messagesEl.children.length === 0) {
        appendMessage(
          "bot",
          "Chào bạn! Mình có thể gợi ý lịch trình **Đà Lạt / Nha Trang**, tính chia **ngân sách 5 khoản**, hoặc gợi ý điểm đi khi **trời mưa**."
        );
        renderSuggestions([
          "Lên plan Đà Lạt 3 ngày 2 đêm cho 2 người, ngân sách 10 triệu",
          "Gợi ý điểm đi khi trời mưa",
          "Cách tính ngân sách 5 khoản",
        ]);
      }
    });

    closeBtn.addEventListener("click", () => panel.classList.remove("open"));
    formEl.addEventListener("submit", (e) => {
      e.preventDefault();
      sendMessage(inputEl.value);
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", createWidget);
  } else {
    createWidget();
  }
})();