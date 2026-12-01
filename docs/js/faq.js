(function () {
  var list = document.querySelector("[data-faq-list]");
  if (!list) return;
  var faqDataBase = new URL("../", document.currentScript.src);

  function appendInline(parent, text) {
    var tokens = String(text).split(/(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g);
    tokens.forEach(function (token) {
      if (token.slice(0, 2) === "**" && token.slice(-2) === "**") {
        var strong = document.createElement("strong");
        strong.textContent = token.slice(2, -2);
        parent.appendChild(strong);
      } else if (token.charAt(0) === "`" && token.slice(-1) === "`") {
        var code = document.createElement("code");
        code.textContent = token.slice(1, -1);
        parent.appendChild(code);
      } else if (token.charAt(0) === "*" && token.slice(-1) === "*") {
        var emphasis = document.createElement("em");
        emphasis.textContent = token.slice(1, -1);
        parent.appendChild(emphasis);
      } else {
        parent.appendChild(document.createTextNode(token));
      }
    });
  }

  function renderAnswer(answer) {
    var container = document.createElement("div");
    container.className = "faq-item__answer";
    var paragraph = [];
    var bullets = [];

    function flushParagraph() {
      if (!paragraph.length) return;
      var element = document.createElement("p");
      appendInline(element, paragraph.join(" "));
      container.appendChild(element);
      paragraph = [];
    }

    function flushBullets() {
      if (!bullets.length) return;
      var listElement = document.createElement("ul");
      bullets.forEach(function (text) {
        var item = document.createElement("li");
        appendInline(item, text);
        listElement.appendChild(item);
      });
      container.appendChild(listElement);
      bullets = [];
    }

    String(answer).split(/\r?\n/).forEach(function (line) {
      var bullet = line.match(/^\s*-\s+(.+)$/);
      if (bullet) {
        flushParagraph();
        bullets.push(bullet[1]);
      } else if (!line.trim()) {
        flushParagraph();
        flushBullets();
      } else {
        flushBullets();
        paragraph.push(line.trim());
      }
    });
    flushParagraph();
    flushBullets();
    return container;
  }

  function hasItems(data) {
    return Array.isArray(data.sections) && data.sections.some(function (section) {
      return Array.isArray(section.items) && section.items.some(function (item) {
        return item && String(item.question || "").trim() && String(item.answer || "").trim();
      });
    });
  }

  function render(data, lang) {
    var sections = Array.isArray(data.sections) ? data.sections.map(function (section) {
      var items = Array.isArray(section.items) ? section.items.filter(function (item) {
        return item && String(item.question || "").trim() && String(item.answer || "").trim();
      }) : [];
      return { title: String(section.title || "").trim(), items: items };
    }).filter(function (section) { return section.title && section.items.length; }) : [];
    list.replaceChildren();
    if (!sections.length) {
      var empty = document.createElement("p");
      empty.textContent = window.Arkusch.i18n.t("faq.empty", lang);
      list.appendChild(empty);
      return;
    }
    sections.forEach(function (section) {
      var topic = document.createElement("section");
      topic.className = "faq-topic";
      var heading = document.createElement("h2");
      heading.textContent = section.title;
      var items = document.createElement("div");
      items.className = "faq-topic__items";
      section.items.forEach(function (item) {
        var details = document.createElement("details");
        details.className = "faq-item";
        var question = document.createElement("summary");
        question.textContent = item.question;
        details.append(question, renderAnswer(item.answer));
        items.appendChild(details);
      });
      topic.append(heading, items);
      list.appendChild(topic);
    });
  }

  function load(lang) {
    var code = lang === "uk" ? "ua" : lang;
    fetch(new URL("FAQ_" + code + ".json", faqDataBase), { cache: "no-store" })
      .then(function (response) {
        if (!response.ok) throw new Error("FAQ data unavailable");
        return response.json();
      })
      .then(function (data) {
        if (code !== "en" && !hasItems(data)) {
          return fetch(new URL("FAQ_en.json", faqDataBase), { cache: "no-store" })
            .then(function (response) {
              if (!response.ok) throw new Error("English FAQ data unavailable");
              return response.json();
            })
            .then(function (english) { render(english, lang); });
        }
        render(data, lang);
      })
      .catch(function (error) { console.error("Could not load FAQ data.", error); });
  }

  document.addEventListener("arkusch:lang", function (event) { load(event.detail); });
})();