function resolveApiUrl() {
  const params = new URLSearchParams(window.location.search);
  const override = params.get("api");
  if (override) {
    try {
      const parsed = new URL(override);
      if (
        parsed.protocol === "http:" &&
        (parsed.hostname === "127.0.0.1" || parsed.hostname === "localhost")
      ) {
        return parsed.toString();
      }
    } catch (_err) {
      // Ignore malformed override and fall back to default local backend URL.
    }
  }
  if (window.location.origin.startsWith("http") && window.location.port === "8001") {
    return "/api/chat";
  }
  return "http://127.0.0.1:8001/api/chat";
}

const API_URL = resolveApiUrl();

const DEFAULT_SCHOOL_ID = "RPGS001";
const DEFAULT_USER_ID = "STU101";

const WELCOME_TEXT =
  "Greetings! 🙏 ✨\n\n" +
  "Welcome to GJ Infotech (P) Ltd ! I'm GJ Assistant, your intelligent school guide.\n\n" +
  "How can I assist you today? Feel free to ask about admissions, fees, facilities, academics, or anything else!";

const QUICK_REPLIES = [
  "School Management System",
  "School Website Help",
  "HPC Guidelines",
  "HPC Entry Guidelines",
];

const chatShell = document.getElementById("chat-shell");
const chatForm = document.getElementById("chat-form");
const questionInput = document.getElementById("question-input");
const sendButton = document.getElementById("send-button");
const restartButton = document.getElementById("restart-button");
const closeButton = document.getElementById("close-button");
const reopenButton = document.getElementById("reopen-button");
const chatMessages = document.getElementById("chat-messages");
const loadingIndicator = document.getElementById("loading-indicator");
const errorBanner = document.getElementById("error-banner");

function appendMessage(text, role) {
  const wrapper = document.createElement("div");
  wrapper.className = `message ${role}`;

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = text;

  wrapper.appendChild(bubble);
  chatMessages.appendChild(wrapper);
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

function renderQuickReplies(labels) {
  if (!Array.isArray(labels) || labels.length === 0) {
    return;
  }

  const chipsRow = document.createElement("div");
  chipsRow.className = "quick-replies";

  labels.forEach((label) => {
    const cleanLabel = typeof label === "string" ? label.trim() : "";
    if (!cleanLabel) {
      return;
    }
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "quick-reply-btn";
    btn.textContent = cleanLabel;
    btn.addEventListener("click", () => {
      submitQuestion(cleanLabel);
    });
    chipsRow.appendChild(btn);
  });

  if (chipsRow.children.length > 0) {
    chatMessages.appendChild(chipsRow);
    chatMessages.scrollTop = chatMessages.scrollHeight;
  }
}

function renderInitialMessages() {
  chatMessages.innerHTML = "";
  appendMessage(WELCOME_TEXT, "bot");
  renderQuickReplies(QUICK_REPLIES);
}

function setLoading(isLoading) {
  loadingIndicator.classList.toggle("hidden", !isLoading);
  questionInput.disabled = isLoading;
  sendButton.disabled = isLoading;
  chatMessages.querySelectorAll(".quick-reply-btn").forEach((btn) => {
    btn.disabled = isLoading;
  });
}

function showError(message) {
  errorBanner.textContent = message;
  errorBanner.classList.remove("hidden");
}

function clearError() {
  errorBanner.textContent = "";
  errorBanner.classList.add("hidden");
}

async function submitQuestion(rawQuestion) {
  clearError();

  const question = rawQuestion.trim();
  if (!question) {
    showError("Please enter a question before sending.");
    questionInput.focus();
    return;
  }

  appendMessage(question, "user");
  questionInput.value = "";
  setLoading(true);

  try {
    const response = await fetch(API_URL, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        school_id: DEFAULT_SCHOOL_ID,
        user_id: DEFAULT_USER_ID,
        question,
      }),
    });

    const data = await response.json().catch(() => null);

    if (!response.ok) {
      const detail =
        data && typeof data.detail === "string"
          ? data.detail
          : `Request failed with status ${response.status}.`;
      showError(detail);
      const bubbleText =
        response.status === 429
          ? detail
          : `Sorry, I could not process that request: ${detail}`;
      appendMessage(bubbleText, "bot error");
      return;
    }

    const answerText =
      data && typeof data.answer === "string" && data.answer.trim()
        ? data.answer
        : "No answer was returned by the server.";
    appendMessage(answerText, "bot");
    if (data && Array.isArray(data.follow_ups) && data.follow_ups.length > 0) {
      renderQuickReplies(data.follow_ups);
    }
  } catch (_err) {
    const message =
      "Unable to reach the chatbot backend. Please ensure the FastAPI server is running on http://127.0.0.1:8001.";
    showError(message);
    appendMessage(message, "bot error");
  } finally {
    setLoading(false);
    questionInput.focus();
  }
}

chatForm.addEventListener("submit", (event) => {
  event.preventDefault();
  submitQuestion(questionInput.value);
});

restartButton.addEventListener("click", () => {
  clearError();
  renderInitialMessages();
  questionInput.value = "";
  questionInput.focus();
});

closeButton.addEventListener("click", () => {
  chatShell.classList.add("hidden");
  reopenButton.classList.remove("hidden");
});

reopenButton.addEventListener("click", () => {
  reopenButton.classList.add("hidden");
  chatShell.classList.remove("hidden");
  questionInput.focus();
});

renderInitialMessages();
