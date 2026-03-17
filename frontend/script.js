// script.js - Основная логика Mini App

let tg = window.Telegram.WebApp;
let user = null;
let userId = null;
let currentTempPhone = null;

// Инициализация при загрузке
tg.ready();
tg.expand();

// Получаем данные пользователя
const initData = tg.initData;
const initDataUnsafe = tg.initDataUnsafe;

// Авторизация на сервере
async function initAuth() {
  try {
    const response = await fetch("/api/auth/init", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ initData: initData }),
    });

    const data = await response.json();

    if (data.success) {
      user = data.user;
      userId = user.id;
      document.getElementById("userInfo").textContent =
        `👤 ${user.first_name || user.username || "User"}`;

      // Загружаем данные
      loadAccounts();
      loadStats();
      loadSettings();
      loadMailingLogs();
    }
  } catch (error) {
    console.error("Auth error:", error);
    tg.showAlert("Ошибка авторизации");
  }
}

// Загрузка аккаунтов
async function loadAccounts() {
  try {
    const response = await fetch("/api/accounts", {
      headers: {
        "X-User-Id": userId,
      },
    });

    const accounts = await response.json();

    // Обновляем селекты
    const parserSelect = document.getElementById("parserAccountSelect");
    const mailingSelect = document.getElementById("mailingAccountSelect");

    parserSelect.innerHTML = '<option value="">-- Выберите аккаунт --</option>';
    mailingSelect.innerHTML =
      '<option value="">-- Выберите аккаунт --</option>';

    // Список аккаунтов
    const accountsList = document.getElementById("accountsList");
    accountsList.innerHTML = "";

    accounts.forEach((acc) => {
      // Добавляем в селекты
      parserSelect.innerHTML += `<option value="${acc.id}">${acc.account_name} (${acc.account_phone})</option>`;
      mailingSelect.innerHTML += `<option value="${acc.id}">${acc.account_name}</option>`;

      // Добавляем в список
      accountsList.innerHTML += `
                <div class="account-item">
                    <div class="account-info">
                        <span class="account-name">${acc.account_name}</span>
                        <span class="account-badge">${acc.is_active ? "✅ Активен" : "❌ Неактивен"}</span>
                        <div class="account-stats">
                            📥 Парсинг: ${acc.messages_parsed} | 🎯 Клиентов: ${acc.clients_found} | 📤 Отправлено: ${acc.messages_sent}
                        </div>
                    </div>
                </div>
            `;
    });
  } catch (error) {
    console.error("Load accounts error:", error);
  }
}

// Загрузка статистики
async function loadStats() {
  try {
    const response = await fetch("/api/stats", {
      headers: {
        "X-User-Id": userId,
      },
    });

    const stats = await response.json();

    document.getElementById("statClients").textContent = stats.total_clients;
    document.getElementById("statSent").textContent = stats.total_sent;
    document.getElementById("statAccounts").textContent = stats.active_accounts;
  } catch (error) {
    console.error("Load stats error:", error);
  }
}

// Загрузка настроек
async function loadSettings() {
  try {
    const response = await fetch("/api/settings", {
      headers: {
        "X-User-Id": userId,
      },
    });

    const settings = await response.json();

    document.getElementById("settingsKeywords").value =
      settings.keywords?.join("\n") || "";
    document.getElementById("settingsGroups").value =
      settings.target_groups?.join("\n") || "";
  } catch (error) {
    console.error("Load settings error:", error);
  }
}

// Загрузка логов рассылки
async function loadMailingLogs() {
  try {
    const response = await fetch("/api/mailing/history", {
      headers: {
        "X-User-Id": userId,
      },
    });

    const logs = await response.json();

    const logsList = document.getElementById("mailingLogsList");
    logsList.innerHTML =
      logs
        .map(
          (log) => `
            <div class="log-item log-${log.status}">
                <strong>${log.group_name}</strong> - 
                ${log.status === "success" ? "✅ Успешно" : "❌ Ошибка: " + (log.error_text || "")}
                <br>
                <small>${new Date(log.sent_at).toLocaleString()}</small>
            </div>
        `,
        )
        .join("") || "<p>История пуста</p>";
  } catch (error) {
    console.error("Load mailing logs error:", error);
  }
}

// Добавление аккаунта
document.getElementById("addAccountBtn").addEventListener("click", async () => {
  const phone = document.getElementById("accountPhone").value;

  if (!phone) {
    tg.showAlert("Введите номер телефона");
    return;
  }

  try {
    const response = await fetch("/api/accounts/add", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-User-Id": userId,
      },
      body: JSON.stringify({ phone }),
    });

    const data = await response.json();

    if (data.success) {
      currentTempPhone = phone;
      document.getElementById("verificationSection").style.display = "block";
      tg.showAlert("Код отправлен в Telegram");
    } else {
      tg.showAlert("Ошибка: " + data.error);
    }
  } catch (error) {
    console.error("Add account error:", error);
    tg.showAlert("Ошибка добавления аккаунта");
  }
});

// Подтверждение аккаунта
document
  .getElementById("verifyAccountBtn")
  .addEventListener("click", async () => {
    const code = document.getElementById("verificationCode").value;
    const password = document.getElementById("verificationPassword").value;

    if (!code) {
      tg.showAlert("Введите код");
      return;
    }

    try {
      const response = await fetch("/api/accounts/verify", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-User-Id": userId,
        },
        body: JSON.stringify({
          phone: currentTempPhone,
          code,
          password: password || undefined,
        }),
      });

      const data = await response.json();

      if (data.success) {
        tg.showAlert("Аккаунт успешно добавлен!");
        document.getElementById("verificationSection").style.display = "none";
        document.getElementById("accountPhone").value = "";
        document.getElementById("verificationCode").value = "";
        document.getElementById("verificationPassword").value = "";
        loadAccounts();
      } else {
        tg.showAlert("Ошибка: " + data.error);
      }
    } catch (error) {
      console.error("Verify account error:", error);
      tg.showAlert("Ошибка подтверждения");
    }
  });

// Запуск парсинга
document
  .getElementById("startParserBtn")
  .addEventListener("click", async () => {
    const sessionId = document.getElementById("parserAccountSelect").value;
    const groups = document
      .getElementById("parserGroups")
      .value.split("\n")
      .filter((g) => g.trim());
    const keywords = document
      .getElementById("parserKeywords")
      .value.split("\n")
      .filter((k) => k.trim());
    const limit = parseInt(document.getElementById("parserLimit").value);

    if (!sessionId) {
      tg.showAlert("Выберите аккаунт");
      return;
    }

    if (groups.length === 0) {
      tg.showAlert("Введите группы для парсинга");
      return;
    }

    if (keywords.length === 0) {
      tg.showAlert("Введите ключевые слова");
      return;
    }

    document.getElementById("startParserBtn").textContent = "⏳ Парсинг...";
    document.getElementById("startParserBtn").disabled = true;

    try {
      const response = await fetch("/api/parse", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-User-Id": userId,
        },
        body: JSON.stringify({
          session_id: parseInt(sessionId),
          groups,
          keywords,
          limit,
        }),
      });

      const data = await response.json();

      if (data.success) {
        const resultsDiv = document.getElementById("parserResults");
        const resultsList = document.getElementById("resultsList");

        resultsList.innerHTML = data.clients
          .map(
            (client) => `
                <div class="client-item">
                    <div class="client-header">
                        <span class="client-category category-${client.category}">${client.category}</span>
                        <span class="client-score score-${client.score > 70 ? "high" : client.score > 40 ? "medium" : "low"}">
                            ${client.score}%
                        </span>
                    </div>
                    <div class="client-message">${client.text.substring(0, 150)}...</div>
                    <div>
                        <small>📌 ${client.chat_name} | 👤 ${client.sender_name}</small>
                    </div>
                    <a href="${client.message_link}" target="_blank" class="client-link">🔗 Перейти</a>
                </div>
            `,
          )
          .join("");

        resultsDiv.style.display = "block";
        tg.showAlert(`Найдено ${data.total} клиентов!`);
        loadStats();
      } else {
        tg.showAlert("Ошибка: " + data.error);
      }
    } catch (error) {
      console.error("Parse error:", error);
      tg.showAlert("Ошибка парсинга");
    } finally {
      document.getElementById("startParserBtn").textContent =
        "▶ Запустить парсинг";
      document.getElementById("startParserBtn").disabled = false;
    }
  });

// Запуск рассылки
document
  .getElementById("startMailingBtn")
  .addEventListener("click", async () => {
    const sessionId = document.getElementById("mailingAccountSelect").value;
    const groups = document
      .getElementById("mailingGroups")
      .value.split("\n")
      .filter((g) => g.trim());
    const message = document.getElementById("mailingMessage").value;
    const interval = parseInt(document.getElementById("mailingInterval").value);

    if (!sessionId) {
      tg.showAlert("Выберите аккаунт");
      return;
    }

    if (groups.length === 0) {
      tg.showAlert("Введите группы для рассылки");
      return;
    }

    if (!message) {
      tg.showAlert("Введите текст сообщения");
      return;
    }

    document.getElementById("startMailingBtn").textContent = "⏳ Рассылка...";
    document.getElementById("startMailingBtn").disabled = true;

    try {
      const response = await fetch("/api/mailing/start", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-User-Id": userId,
        },
        body: JSON.stringify({
          session_id: parseInt(sessionId),
          groups,
          message,
          interval,
        }),
      });

      const data = await response.json();

      if (data.success) {
        tg.showAlert("Рассылка запущена в фоне");
        // Ждем немного и обновляем логи
        setTimeout(loadMailingLogs, 5000);
      } else {
        tg.showAlert("Ошибка: " + data.error);
      }
    } catch (error) {
      console.error("Mailing error:", error);
      tg.showAlert("Ошибка запуска рассылки");
    } finally {
      document.getElementById("startMailingBtn").textContent =
        "▶ Запустить рассылку";
      document.getElementById("startMailingBtn").disabled = false;
    }
  });

// Сохранение ключевых слов
document
  .getElementById("saveKeywordsBtn")
  .addEventListener("click", async () => {
    const keywords = document
      .getElementById("settingsKeywords")
      .value.split("\n")
      .filter((k) => k.trim());

    try {
      const response = await fetch("/api/settings/keywords", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-User-Id": userId,
        },
        body: JSON.stringify({ keywords }),
      });

      const data = await response.json();

      if (data.success) {
        tg.showAlert("Настройки сохранены");
      }
    } catch (error) {
      console.error("Save keywords error:", error);
      tg.showAlert("Ошибка сохранения");
    }
  });

// Сохранение групп
document.getElementById("saveGroupsBtn").addEventListener("click", async () => {
  const groups = document
    .getElementById("settingsGroups")
    .value.split("\n")
    .filter((g) => g.trim());

  try {
    const response = await fetch("/api/settings/groups", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-User-Id": userId,
      },
      body: JSON.stringify({ groups }),
    });

    const data = await response.json();

    if (data.success) {
      tg.showAlert("Настройки сохранены");
    }
  } catch (error) {
    console.error("Save groups error:", error);
    tg.showAlert("Ошибка сохранения");
  }
});

// Переключение вкладок
document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    // Убираем активный класс со всех
    document
      .querySelectorAll(".tab-btn")
      .forEach((b) => b.classList.remove("active"));
    document
      .querySelectorAll(".tab-pane")
      .forEach((p) => p.classList.remove("active"));

    // Добавляем активный класс выбранной вкладке
    btn.classList.add("active");
    const tabId = btn.dataset.tab;
    document.getElementById(`tab-${tabId}`).classList.add("active");

    // Загружаем данные для вкладки
    if (tabId === "accounts") {
      loadAccounts();
    } else if (tabId === "mailing") {
      loadMailingLogs();
    } else if (tabId === "settings") {
      loadStats();
    }
  });
});

// Запускаем авторизацию при загрузке
initAuth();
