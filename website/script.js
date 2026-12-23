/*
 * FoodLabel AI frontend
 * - Image upload and preview
 * - Drag and drop
 * - OCR scanning
 * - Ingredient identification
 * - Health and regulatory information
 * - Source references
 * - RAG question answering
 * - Clickable suggested questions and ingredient cards
 */

"use strict";

const API_BASE_URL = "http://127.0.0.1:8000";
const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

const labelInput = $("#labelInput");
const dropZone = $("#dropZone");
const filePreview = $("#filePreview");
const previewImage = $("#previewImage");
const fileName = $("#fileName");
const fileSize = $("#fileSize");
const scanButton = $("#scanButton");
const scanNotice = $("#scanNotice");
const questionInput = $("#questionInput");
const askButton = $("#askButton");
const askNotice = $("#askNotice");
const charCount = $("#charCount");
const answerPanel = $("#answerPanel");
const answerText = $("#answerText");
const answerSources = $("#answerSources");

let selectedFile = null;
let currentObjectUrl = null;

// Footer year
const yearElement = $("#year");
if (yearElement) yearElement.textContent = new Date().getFullYear();

// Mobile navigation
const menuToggle = $("#menuToggle");
const primaryNav = $("#primaryNav");

if (menuToggle && primaryNav) {
  menuToggle.addEventListener("click", () => {
    const isOpen = primaryNav.classList.toggle("open");
    menuToggle.setAttribute("aria-expanded", String(isOpen));

    const label = $(".menu-label", menuToggle);
    if (label) label.textContent = isOpen ? "Close" : "Menu";
  });

  $$(".desktop-nav a").forEach((link) => {
    link.addEventListener("click", () => {
      primaryNav.classList.remove("open");
      menuToggle.setAttribute("aria-expanded", "false");

      const label = $(".menu-label", menuToggle);
      if (label) label.textContent = "Menu";
    });
  });
}

// Status messages
function setNotice(element, message, kind = "info") {
  if (!element) return;
  element.textContent = message;
  element.dataset.kind = kind;
}

// Character counter
function updateCharacterCount() {
  if (!questionInput) return;

  if (questionInput.value.length > 500) {
    questionInput.value = questionInput.value.slice(0, 500);
  }

  if (charCount) {
    charCount.textContent = `${questionInput.value.length} / 500`;
  }
}

// Set a question from a suggestion or ingredient card
function setQuestion(question) {
  if (!questionInput || !question) return;

  questionInput.value = String(question).trim().slice(0, 500);
  questionInput.dispatchEvent(new Event("input", { bubbles: true }));
  updateCharacterCount();

  setNotice(
    askNotice,
    "Question selected. Click Ask FoodLabel AI to get an answer."
  );

  const askSection = $("#ask");
  if (askSection) {
    askSection.scrollIntoView({
      behavior: "smooth",
      block: "start"
    });
  }

  questionInput.focus({ preventScroll: true });
  console.log("Selected question:", questionInput.value);
}

// Image selection and preview
function showSelectedFile(file) {
  if (!file) return;

  const allowedTypes = [
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/bmp",
    "image/tiff"
  ];

  if (!allowedTypes.includes(file.type)) {
    setNotice(
      scanNotice,
      "Please choose a JPG, PNG, WEBP, BMP or TIFF image.",
      "error"
    );
    return;
  }

  if (file.size > 10 * 1024 * 1024) {
    setNotice(
      scanNotice,
      "This image is larger than 10 MB. Please choose a smaller image.",
      "error"
    );
    return;
  }

  selectedFile = file;

  if (currentObjectUrl) {
    URL.revokeObjectURL(currentObjectUrl);
  }

  currentObjectUrl = URL.createObjectURL(file);

  if (previewImage) previewImage.src = currentObjectUrl;
  if (fileName) fileName.textContent = file.name;

  if (fileSize) {
    fileSize.textContent =
      `${(file.size / 1024 / 1024).toFixed(2)} MB · Previewed locally`;
  }

  if (filePreview) filePreview.classList.remove("hidden");
  if (scanButton) scanButton.disabled = false;

  setNotice(scanNotice, "Your image is ready to scan.");
}

if (labelInput) {
  labelInput.addEventListener("change", (event) => {
    showSelectedFile(event.target.files[0]);
  });
}

// Drag and drop
if (dropZone) {
  ["dragenter", "dragover"].forEach((eventName) => {
    dropZone.addEventListener(eventName, (event) => {
      event.preventDefault();
      dropZone.classList.add("dragover");
    });
  });

  ["dragleave", "drop"].forEach((eventName) => {
    dropZone.addEventListener(eventName, (event) => {
      event.preventDefault();
      dropZone.classList.remove("dragover");
    });
  });

  dropZone.addEventListener("drop", (event) => {
    showSelectedFile(event.dataTransfer.files[0]);
  });
}

// Remove selected image
const removeFileButton = $("#removeFile");

if (removeFileButton) {
  removeFileButton.addEventListener("click", () => {
    selectedFile = null;

    if (labelInput) labelInput.value = "";
    if (filePreview) filePreview.classList.add("hidden");
    if (scanButton) scanButton.disabled = true;

    if (currentObjectUrl) {
      URL.revokeObjectURL(currentObjectUrl);
    }

    currentObjectUrl = null;

    if (previewImage) previewImage.removeAttribute("src");

    setNotice(scanNotice, "Choose an image to begin scanning.");
  });
}

// Create a heading
function createHeading(text) {
  const heading = document.createElement("h4");
  heading.textContent = text;
  return heading;
}

// Create ingredient result cards
function createIngredientCard(ingredient) {
  const card = document.createElement("article");
  card.className = "ingredient-result";

  const title = document.createElement("h3");
  title.textContent =
    ingredient.ingredient || ingredient.name || "Unknown ingredient";
  card.appendChild(title);

  const codeParts = [];

  if (ingredient.ins_number) {
    codeParts.push(`INS ${ingredient.ins_number}`);
  }

  if (ingredient.e_number) {
    codeParts.push(ingredient.e_number);
  }

  const codes = document.createElement("p");
  codes.textContent = codeParts.length
    ? codeParts.join(" · ")
    : "Additive code not available";
  card.appendChild(codes);

  const functionText = document.createElement("p");
  functionText.textContent =
    `Function: ${ingredient.function || "Not available"}`;
  card.appendChild(functionText);

  if (Array.isArray(ingredient.matched_as) && ingredient.matched_as.length) {
    const matched = document.createElement("p");
    matched.textContent =
      `Detected from label: ${ingredient.matched_as.join(", ")}`;
    card.appendChild(matched);
  }

  card.appendChild(createHeading("Potential health effects"));

  const healthText = document.createElement("p");
  healthText.textContent =
    ingredient.health_effects ||
    "Ingredient-specific health information has not been verified.";
  card.appendChild(healthText);

  card.appendChild(createHeading("Regulatory status"));

  const regulatoryText = document.createElement("p");
  regulatoryText.textContent =
    ingredient.regulatory_status ||
    "Regulatory status has not been verified for the relevant country.";
  card.appendChild(regulatoryText);

  const sources = Array.isArray(ingredient.sources)
    ? ingredient.sources
    : [];

  const validSources = sources.filter(
    (source) =>
      source &&
      typeof source.url === "string" &&
      /^https?:\/\//i.test(source.url)
  );

  if (validSources.length) {
    card.appendChild(createHeading("Evidence and references"));

    const list = document.createElement("ul");

    validSources.forEach((source) => {
      const item = document.createElement("li");
      const link = document.createElement("a");

      link.href = source.url;
      link.textContent = source.name || "View source";
      link.target = "_blank";
      link.rel = "noopener noreferrer";

      item.appendChild(link);
      list.appendChild(item);
    });

    card.appendChild(list);
  } else {
    const message = document.createElement("p");
    message.textContent =
      "No ingredient-specific references have been added yet.";
    card.appendChild(message);
  }

  return card;
}

// Display source references
function createSourceList(sources) {
  const section = document.createElement("section");
  section.className = "answer-source-list";

  const heading = document.createElement("h3");
  heading.textContent = "Sources and evidence";
  section.appendChild(heading);

  const list = document.createElement("ul");

  sources.forEach((source) => {
    const item = document.createElement("li");

    if (typeof source === "string") {
      item.textContent = source;
    } else if (
      source &&
      source.url &&
      /^https?:\/\//i.test(source.url)
    ) {
      const link = document.createElement("a");
      link.href = source.url;
      link.textContent = source.source || source.name || "View source";
      link.target = "_blank";
      link.rel = "noopener noreferrer";

      item.appendChild(link);

      if (source.page !== undefined && source.page !== null) {
        item.appendChild(
          document.createTextNode(`, page ${source.page}`)
        );
      }
    } else {
      item.textContent = source?.source || source?.name || "Source";
    }

    list.appendChild(item);
  });

  section.appendChild(list);
  return section;
}

// Display evidence passages separately
function displayEvidence(evidence) {
  if (!Array.isArray(evidence) || evidence.length === 0) {
    return false;
  }

  const heading = document.createElement("h3");
  heading.textContent = "Evidence and supporting sources";
  heading.style.marginTop = "24px";
  answerSources.appendChild(heading);

  const count = document.createElement("p");
  count.textContent = `${evidence.length} relevant evidence passage(s) found.`;
  answerSources.appendChild(count);

  evidence.forEach((item, index) => {
    const card = document.createElement("article");
    card.className = "evidence-card";

    Object.assign(card.style, {
      padding: "16px",
      margin: "12px 0",
      border: "1px solid #d9e3f5",
      borderLeft: "4px solid #3156a6",
      borderRadius: "10px",
      background: "#f7f9ff"
    });

    const title = document.createElement("h4");
    title.textContent = `Evidence ${item.id || index + 1}`;
    title.style.margin = "0 0 12px 0";
    title.style.color = "#24458c";
    card.appendChild(title);

    const passage = document.createElement("p");
    passage.textContent = item.text || "No passage text available.";

    Object.assign(passage.style, {
      margin: "0 0 12px 0",
      lineHeight: "1.7",
      whiteSpace: "pre-wrap",
      overflowWrap: "anywhere"
    });

    card.appendChild(passage);

    const source = document.createElement("p");
    source.style.fontSize = "0.9rem";

    source.textContent = `Source: ${item.source || "Unknown source"}`;

    if (item.page !== undefined && item.page !== null) {
      source.appendChild(
        document.createTextNode(` · Page ${item.page}`)
      );
    }

    card.appendChild(source);

    if (item.url && /^https?:\/\//i.test(item.url)) {
      const link = document.createElement("a");
      link.href = item.url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = "Open source";
      link.style.display = "inline-block";
      link.style.marginTop = "8px";
      card.appendChild(link);
    }

    answerSources.appendChild(card);

    if (index < evidence.length - 1) {
      const divider = document.createElement("hr");
      divider.style.border = "0";
      divider.style.borderTop = "1px solid #e2e8f0";
      divider.style.margin = "18px 0";
      answerSources.appendChild(divider);
    }
  });

  return true;
}

// Display scan results or RAG answers
function showAnswer(data, mode = "question") {
  if (!answerText || !answerSources || !answerPanel) return;

  answerText.textContent =
    data.answer || "The backend did not return an answer.";

  answerSources.replaceChildren();

  if (mode === "scan") {
    const heading = document.createElement("h3");
    heading.textContent = "Ingredients identified";
    answerSources.appendChild(heading);

    const ingredients = Array.isArray(data.ingredients)
      ? data.ingredients
      : [];

    if (ingredients.length) {
      const count = document.createElement("p");
      count.textContent =
        `Matched ${ingredients.length} ingredient(s) in the label.`;
      answerSources.appendChild(count);

      ingredients.forEach((ingredient) => {
        answerSources.appendChild(createIngredientCard(ingredient));
      });
    } else {
      const message = document.createElement("p");
      message.textContent =
        "No known ingredients were matched. This does not mean the " +
        "product contains no additives. Try a clearer image of the " +
        "ingredients list.";
      answerSources.appendChild(message);
    }

    if (data.extracted_text) {
      const details = document.createElement("details");
      const summary = document.createElement("summary");
      const extracted = document.createElement("pre");

      summary.textContent = "View extracted label text";
      extracted.textContent = data.extracted_text;

      details.append(summary, extracted);
      answerSources.appendChild(details);
    }
  }

  const evidence = Array.isArray(data.evidence) ? data.evidence : [];

  if (mode === "question" && evidence.length) {
    displayEvidence(evidence);
  } else if (Array.isArray(data.sources) && data.sources.length) {
    answerSources.appendChild(createSourceList(data.sources));
  }

  answerPanel.classList.remove("hidden");
}

// Scan uploaded label
if (scanButton) {
  scanButton.addEventListener("click", async () => {
    if (!selectedFile) {
      setNotice(scanNotice, "Choose an image to begin scanning.", "error");
      return;
    }

    scanButton.disabled = true;
    scanButton.textContent = "Scanning…";

    try {
      const formData = new FormData();
      formData.append("file", selectedFile);

      const response = await fetch(`${API_BASE_URL}/scan`, {
        method: "POST",
        body: formData
      });

      if (!response.ok) {
        let message = `Server returned ${response.status}`;

        try {
          const errorData = await response.json();
          if (errorData.detail) message += `: ${errorData.detail}`;
        } catch (_) {}

        throw new Error(message);
      }

      const data = await response.json();
      showAnswer(data, "scan");

      const count = Array.isArray(data.ingredients)
        ? data.ingredients.length
        : 0;

      setNotice(
        scanNotice,
        count
          ? `Scan complete: ${count} ingredient(s) matched.`
          : "Scan complete, but no known ingredients were matched."
      );

      if (answerPanel) {
        answerPanel.scrollIntoView({
          behavior: "smooth",
          block: "start"
        });
      }
    } catch (error) {
      setNotice(
        scanNotice,
        `Could not scan the image: ${error.message}. Check that the Python backend is running.`,
        "error"
      );
    } finally {
      scanButton.disabled = !selectedFile;
      scanButton.innerHTML =
        'Scan label <span aria-hidden="true">→</span>';
    }
  });
}

// Update question character count
if (questionInput) {
  questionInput.addEventListener("input", updateCharacterCount);
}

// Suggested questions and ingredient directory
// Event delegation also works for dynamically rendered cards.
document.addEventListener("click", (event) => {
  const target = event.target;

  if (!(target instanceof Element)) return;

  // Preserve normal link navigation.
  if (target.closest("a")) return;

  // Suggested question elements
  const questionElement = target.closest("[data-question]");

  if (questionElement) {
    const question = questionElement.getAttribute("data-question");

    if (question) {
      event.preventDefault();
      setQuestion(question);
    }

    return;
  }

  // Ingredient cards that use a data attribute or a recognizable class.
  const ingredientElement = target.closest(
    "[data-ingredient], [data-ingredient-name], " +
    ".ingredient-card, .explore-ingredient"
  );

  if (!ingredientElement) return;

  const ingredient =
    ingredientElement.getAttribute("data-ingredient") ||
    ingredientElement.getAttribute("data-ingredient-name") ||
    ingredientElement.querySelector(
      "h3, h4, .ingredient-name, .card-title"
    )?.textContent?.trim();

  if (!ingredient) return;

  const customQuestion =
    ingredientElement.getAttribute("data-prompt") ||
    ingredientElement.getAttribute("data-query");

  const question = customQuestion ||
    `What are the health effects, safety information, and regulatory status of ${ingredient}?`;

  event.preventDefault();
  setQuestion(question);
});

// Ask the RAG system a question
async function askQuestion() {
  if (!questionInput || !askButton) return;

  const question = questionInput.value.trim();

  if (!question) {
    setNotice(
      askNotice,
      "Enter a question or choose one of the suggested prompts.",
      "error"
    );
    questionInput.focus();
    return;
  }

  askButton.disabled = true;
  askButton.textContent = "Searching…";

  try {
    const response = await fetch(`${API_BASE_URL}/ask`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify({ question })
    });

    if (!response.ok) {
      let message = `Server returned ${response.status}`;

      try {
        const errorData = await response.json();
        if (errorData.detail) message += `: ${errorData.detail}`;
      } catch (_) {}

      throw new Error(message);
    }

    const data = await response.json();

    showAnswer(data, "question");

    setNotice(
      askNotice,
      "Answer retrieved. Review the cited source passages."
    );

    if (answerPanel) {
      answerPanel.scrollIntoView({
        behavior: "smooth",
        block: "start"
      });
    }
  } catch (error) {
    setNotice(
      askNotice,
      `Could not get an answer: ${error.message}. Check that the Python backend is running.`,
      "error"
    );
  } finally {
    askButton.disabled = false;
    askButton.innerHTML =
      'Ask FoodLabel AI <span aria-hidden="true">→</span>';
  }
}

if (askButton) {
  askButton.addEventListener("click", askQuestion);
}

// Ctrl+Enter / Cmd+Enter submits the question
if (questionInput) {
  questionInput.addEventListener("keydown", (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
      askQuestion();
    }
  });
}

console.log("FoodLabel AI frontend script loaded successfully.");