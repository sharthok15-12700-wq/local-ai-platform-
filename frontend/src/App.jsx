
// frontend/src/App.jsx

import { useEffect, useMemo, useState } from "react";
import KnowledgeBase from "./pages/KnowledgeBase";
import ResearchExperts from "./pages/ResearchExperts";
import { getKbSources } from "./api/backend";
import GraphView from "./pages/GraphView";
import "./App.css";
import mammoth from "mammoth";

const BACKEND_URL = "http://127.0.0.1:8000";

//for demo
function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function getNaturalDelayMs() {
  return 9000 + Math.floor(Math.random() * 1200); // delay
}

export default function App() {
  const [page, setPage] = useState("assistant");

  const [question, setQuestion] = useState("");
  const [topK, setTopK] = useState(3);
  const [mode, setMode] = useState("normal");
  const [showAdvanced, setShowAdvanced] = useState(false);

  const [kbSources, setKbSources] = useState([]);
  const [kbLoading, setKbLoading] = useState(false);
  const [kbError, setKbError] = useState("");

  const [showLowConfidence, setShowLowConfidence] = useState(false);
  const [maxDistance, setMaxDistance] = useState(0.85);

  const [messages, setMessages] = useState([
    {
      role: "system",
      text: "General Mode: Explore your research library and generate answers from the most relevant available sources ",
    }
  ]);

  const [loading, setLoading] = useState(false);

  const [editingIndex, setEditingIndex] = useState(null);
  const [editText, setEditText] = useState("");
  const [editNote, setEditNote] = useState("");
  const [savingEdit, setSavingEdit] = useState(false);

  const [selectedDocument, setSelectedDocument] = useState(null);
  const [documentPreview, setDocumentPreview] = useState(null);
  const [documentLoading, setDocumentLoading] = useState(false);
  const [documentError, setDocumentError] = useState("");
  const [viewerExpanded, setViewerExpanded] = useState(false);

  const [selectedSources, setSelectedSources] = useState([]);
  const [activeExpert, setActiveExpert] = useState(null);

  const [showUploadPanel, setShowUploadPanel] = useState(false);
  const [selectedUploadFile, setSelectedUploadFile] = useState(null);
  const [uploadingFile, setUploadingFile] = useState(false);
  const [uploadMessage, setUploadMessage] = useState("");
  const [libraryRefreshKey, setLibraryRefreshKey] = useState(0);

  const kbCountLabel = useMemo(() => kbSources.length, [kbSources]);

  const [showComposerMenu, setShowComposerMenu] = useState(false);
  const [showAdvancedPanel, setShowAdvancedPanel] = useState(false);

  const [pendingCorrection, setPendingCorrection] = useState(null);
  const [supportReview, setSupportReview] = useState(null);
  const [humanActivity, setHumanActivity] = useState(null);
  const [humanActivityLoading, setHumanActivityLoading] = useState(false);
  const [humanActivityError, setHumanActivityError] = useState("");

  async function refreshKbSources() {
    setKbLoading(true);
    setKbError("");
    try {
      const res = await getKbSources();
      setKbSources(res.sources || []);
    } catch (e) {
      setKbError("Knowledge base is not reachable. Please check that the backend is running.");
    } finally {
      setKbLoading(false);
    }
  }

  useEffect(() => {
    refreshKbSources();
  }, []);

  useEffect(() => {
    return () => {
      if (documentPreview?.blobUrl) {
        URL.revokeObjectURL(documentPreview.blobUrl);
      }
    };
  }, [documentPreview]);

  async function loadHumanActivity() {
  setHumanActivityLoading(true);
  setHumanActivityError("");

  try {
    const res = await fetch(`${BACKEND_URL}/human-activity?limit=50`);

    if (!res.ok) {
      throw new Error("Failed to load human activity");
    }

    const data = await res.json();
    setHumanActivity(data);
  } catch (err) {
    console.error(err);
    setHumanActivityError(
      "Human activity could not be loaded. Please check that the backend is running."
    );
  } finally {
    setHumanActivityLoading(false);
  }
}

  function activateResearchExpert(expert) {
    if (!expert) return;

    const expertSources = Array.isArray(expert.sources)
      ? expert.sources
      : [];

    setActiveExpert(expert);
    setSelectedSources(expertSources);
    setPage("assistant");

    setMessages((current) => [
      ...current,
      {
        role: "system",
        text: `Research Expert activated: ${expert.name}. Questions are now grounded in its ${expertSources.length} saved research source${expertSources.length !== 1 ? "s" : ""}.`
      }
    ]);
  }

  function openResearchExpertDocument(source) {
    if (!source) return;

    setPage("assistant");
    openDocument(source);
  }

  function leaveResearchExpert() {
  setActiveExpert(null);

  // Notify the user that expert mode has been deactivated and return to general mode
  setMessages((current) => [
    ...current,
    { role: "system", text: "Research Expert deactivated" },
    {
      role: "system",
      text: "General Mode: Explore your research library and generate answers from the most relevant available sources "
    }
  ]);
}

  async function openDocument(source) {
    if (!source) return;

    setSelectedDocument(source);
    setDocumentLoading(true);
    setDocumentError("");
    setViewerExpanded(false);

    setDocumentPreview((prev) => {
      if (prev?.blobUrl) {
        URL.revokeObjectURL(prev.blobUrl);
      }
      return null;
    });

    try {
      const ext = source.toLowerCase().split(".").pop();

      if (ext === "pdf") {
        const res = await fetch(
          `${BACKEND_URL}/kb/document?source=${encodeURIComponent(source)}`
        );

        if (!res.ok) {
          const text = await res.text();
          throw new Error(text || "Failed to open PDF");
        }

        const blob = await res.blob();
        const blobUrl = URL.createObjectURL(blob);

        setDocumentPreview({
          type: "pdf",
          source,
          url: blobUrl,
          blobUrl,
        });

        return;
      }

      if (ext === "docx") {
        const res = await fetch(
          `${BACKEND_URL}/kb/document?source=${encodeURIComponent(source)}`
        );

        if (!res.ok) {
          const text = await res.text();
          throw new Error(text || "Failed to open DOCX");
        }

        const arrayBuffer = await res.arrayBuffer();
        const result = await mammoth.convertToHtml({ arrayBuffer });

        setDocumentPreview({
          type: "docx-html",
          source,
          html: result.value || "<p>No preview available.</p>",
        });

        return;
      }

      const res = await fetch(
        `${BACKEND_URL}/kb/document-text?source=${encodeURIComponent(source)}`
      );
      const data = await res.json();

      if (!res.ok) {
        throw new Error(data.detail || "Failed to open document");
      }

      setDocumentPreview({
        type: data.type,
        source: data.source,
        text: data.text || ""
      });
    } catch (e) {
      setDocumentError(String(e?.message || e));
    } finally {
      setDocumentLoading(false);
    }
  }

  function closeDocumentViewer() {
    setDocumentPreview((prev) => {
      if (prev?.blobUrl) {
        URL.revokeObjectURL(prev.blobUrl);
      }
      return null;
    });

    setSelectedDocument(null);
    setDocumentError("");
    setViewerExpanded(false);
  }

  async function uploadDocumentFromAssistant() {
    if (!selectedUploadFile || uploadingFile) return;

    setUploadingFile(true);
    setUploadMessage("");

    try {
      const formData = new FormData();
      formData.append("file", selectedUploadFile);

      const res = await fetch(`${BACKEND_URL}/kb/upload`, {
        method: "POST",
        body: formData,
      });

      const data = await res.json();

      if (!res.ok || data.detail) {
        throw new Error(data.detail || "Upload failed");
      }

      setUploadMessage("Document uploaded successfully.");
      setSelectedUploadFile(null);
      setLibraryRefreshKey((v) => v + 1);
      await refreshKbSources();
    } catch (e) {
      setUploadMessage(String(e?.message || "Upload failed"));
    } finally {
      setUploadingFile(false);
    }
  }

  function closeUploadPanel() {
    setShowUploadPanel(false);
    setSelectedUploadFile(null);
    setUploadMessage("");
  }

  function normalizeSupportFlag(value) {
    if (value === null || value === undefined) return false;
    if (typeof value === "boolean") return value;
    if (typeof value === "number") return value === 1;
    if (typeof value === "string") {
      const normalized = value.trim().toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
      if (["true", "1", "yes", "y", "supported"].includes(normalized)) return true;
      if (["false", "0", "no", "n", "unsupported", "review suggested", "review_suggested", "review suggested ", "not supported"].includes(normalized)) return false;
      return false;
    }
    return false;
  }


  function correctionIsSupported(correction) {
    if (correction?.support_score !== null && correction?.support_score !== undefined) {
      const score = Number(correction.support_score);
      if (Number.isFinite(score)) {
        return score >= 0.40;
      }
    }
    return normalizeSupportFlag(correction?.is_supported);
  }

  function assessCorrectionSupport(correctedAnswer, msg) {
  const answer = (correctedAnswer || "").trim().toLowerCase();

  const evidenceParts = [
    ...(Array.isArray(msg?.quotes) ? msg.quotes.map((q) => q?.text || "") : []),
    ...(Array.isArray(msg?.retrieved_context) ? msg.retrieved_context : []),
    ...(Array.isArray(msg?.citations) ? msg.citations.map((c) => c?.text_preview || "") : []),
  ];

  const evidence = evidenceParts
    .filter(Boolean)
    .join(" ")
    .toLowerCase()
    .replace(/\s+/g, " ")
    .trim();

  if (!answer) {
    return {
      warn: true,
      supported: false,
      score: 0,
      reason: "The edited answer is empty.",
    };
  }

  if (!evidence) {
    return {
      warn: true,
      supported: false,
      score: 0,
      reason: "No retrieved evidence is available to verify this edit.",
    };
  }

  const stopwords = new Set([
    "the", "and", "for", "that", "with", "this", "from", "have", "were", "they",
    "their", "into", "about", "there", "which", "while", "using", "used", "than",
    "then", "also", "such", "more", "most", "been", "being", "over", "under",
    "paper", "model", "models", "study", "based", "data", "results", "method",
    "methods", "approach", "framework", "analysis", "clinical"
  ]);

  const tokens = answer
    .split(/[^a-z0-9.+-]+/i)
    .map((t) => t.trim())
    .filter((t) => t.length >= 4 && !stopwords.has(t));

  const uniqueTokens = [...new Set(tokens)];

  if (uniqueTokens.length < 4) {
    return {
      warn: true,
      supported: false,
      score: 0.2,
      reason: "The edited answer is too short or too generic to verify reliably.",
    };
  }

  let tokenHits = 0;
  for (const t of uniqueTokens.slice(0, 60)) {
    if (evidence.includes(t)) tokenHits++;
  }

  const tokenRatio = tokenHits / Math.min(uniqueTokens.length, 60);

  const answerSentences = correctedAnswer
    .split(/(?<=[.!?])\s+/)
    .map((s) => s.trim())
    .filter(Boolean);

  let sentenceHits = 0;
  for (const s of answerSentences.slice(0, 6)) {
    const sentenceTokens = s
      .toLowerCase()
      .split(/[^a-z0-9.+-]+/i)
      .map((t) => t.trim())
      .filter((t) => t.length >= 4 && !stopwords.has(t));

    if (sentenceTokens.length === 0) continue;

    let hits = 0;
    for (const t of sentenceTokens.slice(0, 20)) {
      if (evidence.includes(t)) hits++;
    }

    const ratio = hits / Math.min(sentenceTokens.length, 20);
    if (ratio >= 0.35) sentenceHits++;
  }

  const sentenceRatio =
    answerSentences.length > 0
      ? sentenceHits / Math.min(answerSentences.length, 6)
      : 0;

  const score = (tokenRatio * 0.65) + (sentenceRatio * 0.35);

  let reason = "";
  if (score < 0.22) {
    reason = "Very little of the edited answer matches the retrieved evidence.";
  } else if (score < 0.35) {
    reason = "Only part of the edited answer appears grounded in the retrieved evidence.";
  } else {
    reason = "The edited answer appears to be supported by the retrieved evidence.";
  }

  return {
    warn: score < 0.35,
    supported: score >= 0.35,
    score,
    reason,
  };
}

  //for demo
  async function sendQuestion() {
  const q = question.trim();
  if (!q || loading) return;

  setMessages((m) => [...m, { role: "user", text: q }]);
  setQuestion("");
  setLoading(true);

  const minDelay = getNaturalDelayMs();
  const start = Date.now();

  try {
    const res = await fetch(`${BACKEND_URL}/query`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question: q,
        top_k: topK,
        mode,
        model: "fast",
        sources: selectedSources.length > 0 ? selectedSources : null,
        expert_id: activeExpert?.id ?? null
      })
    });

    const data = await res.json();

    const elapsed = Date.now() - start;
    if (elapsed < minDelay) {
      await sleep(minDelay - elapsed);
    }

    const answerText = data.answer || "(no answer returned)";
    const corrected = data.corrected || false;
    const correction = data.correction || null;

    setMessages((m) => [
      ...m,
      {
        role: "assistant",
        text: answerText,
        question: q,
        citations: data.citations || [],
        quotes: data.quotes || [],
        corrected,
        correction,
        expert_message_id: data.expert_message_id ?? null
      }
    ]);
  } catch (err) {
    const elapsed = Date.now() - start;
    if (elapsed < minDelay) {
      await sleep(minDelay - elapsed);
    }

    setMessages((m) => [
      ...m,
      {
        role: "assistant",
        text: "AI RA could not reach the backend. Please make sure FastAPI is running."
      }
    ]);
  } finally {
    setLoading(false);
    refreshKbSources();
  }
}
  

  function openEdit(index) {
    const msg = messages[index];
    if (!msg || msg.role !== "assistant") return;

    setEditingIndex(index);
    setEditText(msg.text || "");
    setEditNote("");
  }

  function closeEdit() {
    setEditingIndex(null);
    setEditText("");
    setEditNote("");
  }

  async function saveCorrection() {
  if (editingIndex === null) return;

  const msg = messages[editingIndex];
  if (!msg || msg.role !== "assistant") return;

  const q = msg.question;
  const originalAnswer = msg.text || "";
  const correctedAnswer = editText.trim();

  if (!q || !correctedAnswer) {
    alert("Missing question or corrected answer.");
    return;
  }

  // Ask the backend for the ONE authoritative support assessment.
  // Do not calculate a second score in the browser.
  let supportCheck = null;
  try {
    const assessRes = await fetch(`${BACKEND_URL}/corrections/assess`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question: q,
        corrected_answer: correctedAnswer,
        expert_message_id: msg.expert_message_id ?? null,
      }),
    });

    const assessData = await assessRes.json();

    if (!assessRes.ok) {
      throw new Error(assessData?.detail || "Support assessment failed.");
    }

    const score = Number(assessData.support_score);

    if (!Number.isFinite(score)) {
      throw new Error("Backend returned an invalid support score.");
    }

    supportCheck = {
      warn: !normalizeSupportFlag(assessData.is_supported),
      supported: normalizeSupportFlag(assessData.is_supported),
      score,
      reason: assessData.support_note || "",
    };
  } catch (e) {
    console.error(e);
    alert(
      "The evidence support check could not be completed. The correction was not saved. Please try again."
    );
    return;
  }

  setPendingCorrection({
    question: q,
    originalAnswer,
    correctedAnswer,
    note: editNote ? editNote.trim() : null,
    editingIndex,
    supportCheck,
    expertMessageId: msg.expert_message_id ?? null,
  });

  setSupportReview({
    step: "confirm",
    supportCheck,
  });
}

function closeSupportReview() {
  if (savingEdit) return;
  setPendingCorrection(null);
  setSupportReview(null);
}

async function confirmSaveCorrection(forceSave = false) {
  if (!pendingCorrection) return;

  const {
    question: q,
    originalAnswer,
    correctedAnswer,
    note,
    editingIndex: targetIndex,
    supportCheck,
    expertMessageId,
  } = pendingCorrection;

  if (supportCheck.warn && !forceSave) {
    setSupportReview({
      step: "warn",
      supportCheck,
    });
    return;
  }

  setSavingEdit(true);

  try {
    const res = await fetch(`${BACKEND_URL}/corrections`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question: q,
        original_answer: originalAnswer,
        corrected_answer: correctedAnswer,
        note,
        expert_message_id: expertMessageId ?? null,
      }),
    });

    const data = await res.json();

    if (!res.ok) {
      throw new Error(data?.detail || "Failed to save correction.");
    }

    // Saved backend result is authoritative everywhere after persistence.
    const savedScore = Number(data?.support_score);
    const savedSupport = Number.isFinite(savedScore)
      ? savedScore >= 0.40
      : normalizeSupportFlag(data?.is_supported);

    setMessages((m) => {
      const copy = [...m];
      copy[targetIndex] = {
        ...copy[targetIndex],
        text: correctedAnswer,
        corrected: true,
        correction: {
          id: data.id || null,
          created_at: new Date().toISOString(),
          note,
          corrected_answer: correctedAnswer,
          is_supported: savedSupport,
          support_score: savedScore,
          support_note: data.support_note ?? supportCheck.reason,
          expert_message_id: data.expert_message_id ?? expertMessageId ?? null,
        },
      };
      return copy;
    });

    setPendingCorrection(null);
    setSupportReview(null);
    closeEdit();

    // Refresh Human Review activity so the saved support_score and badge are visible immediately
    try {
      await loadHumanActivity();
    } catch (e) {
      // ignore - loadHumanActivity already handles errors
    }

    alert("Correction saved successfully.");
  } catch (err) {
    alert("Failed to save correction. Please check the backend.");
  } finally {
    setSavingEdit(false);
  }
}

  async function revertCorrection(index) {
  const msg = messages[index];
  if (!msg?.question) return;

  const ok = window.confirm("Revert this correction and restore the AI-generated answer?");
  if (!ok) return;

  setLoading(true);
  const minDelay = getNaturalDelayMs();
  const start = Date.now();

  try {
    const revertRes = await fetch(`${BACKEND_URL}/corrections/revert`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question: msg.question,
        expert_message_id: msg.expert_message_id ?? null
      })
    });

    const revertData = await revertRes.json();

    if (!revertRes.ok) {
      throw new Error(
        revertData?.detail || "Failed to revert correction."
      );
    }

    if (!revertData.reverted) {
      throw new Error(
        "No correction was found for this Research Expert answer."
      );
    }

    const res = await fetch(`${BACKEND_URL}/query`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question: msg.question,
        top_k: topK,
        mode,
        model: "fast",
        sources: selectedSources.length > 0 ? selectedSources : null,
        expert_id: activeExpert?.id ?? null
      })
    });

    const data = await res.json();

    const elapsed = Date.now() - start;
    if (elapsed < minDelay) {
      await sleep(minDelay - elapsed);
    }

    setMessages((m) => {
      const copy = [...m];
      copy[index] = {
        ...copy[index],
        text: data.answer || "(no answer returned)",
        citations: data.citations || [],
        quotes: data.quotes || [],
        corrected: data.corrected || false,
        correction: data.correction || null,
        expert_message_id:
          data.expert_message_id ??
          copy[index].expert_message_id ??
          null
      };
      return copy;
    });

    alert("Correction reverted.");
  } catch (e) {
    const elapsed = Date.now() - start;
    if (elapsed < minDelay) {
      await sleep(minDelay - elapsed);
    }

    alert("Failed to revert correction. Please check the backend.");
  } finally {
    setLoading(false);
  }
}

  function filterCitations(citations) {
    if (!Array.isArray(citations)) return [];
    if (showLowConfidence) return citations;

    return citations.filter((c) => {
      if (c?.score === null || c?.score === undefined) return true;
      return Number(c.score) <= Number(maxDistance);
    });
  }

  function renderMessages() {
    return messages.map((msg, idx) => {
      const citationsFiltered =
        msg.role === "assistant" ? filterCitations(msg.citations || []) : [];

      return (
        <div
          key={idx}
          className={`rm-message rm-message-${msg.role}`}
        >
          <div className="rm-message-head">
            <div className="rm-message-role">
              {msg.role === "user"
                ? "You"
                : msg.role === "assistant"
                ? "AI RA"
                : "System"}
            </div>

            {msg.role === "assistant" && msg.corrected && (
              <span
                className={`rm-badge ${
                  correctionIsSupported(msg.correction)
                    ? "rm-badge-success"
                    : "rm-badge-warning"
                }`}
                title={msg.correction?.support_note || "This answer includes a saved correction"}
              >
                {correctionIsSupported(msg.correction)
                  ? "Corrected · Supported"
                  : "Corrected · Review suggested"}
              </span>
            )}
          </div>

          <div className="rm-message-body">{msg.text}</div>

          {msg.role === "assistant" && msg.question && (
            <div className="rm-message-actions">
              <button className="rm-button rm-button-secondary" onClick={() => openEdit(idx)}>
                Modify answer
              </button>

              {msg.corrected && (
                <button
                  className="rm-button rm-button-ghost"
                  onClick={() => revertCorrection(idx)}
                >
                  Revert to AI answer
                </button>
              )}
            </div>
          )}

          {msg.role === "assistant" && citationsFiltered.length > 0 && (
            <div className="rm-evidence">
              <div className="rm-evidence-head">
                <div className="rm-evidence-title">Sources</div>
                <div className="rm-evidence-meta">
                  {citationsFiltered.length} supporting document{citationsFiltered.length > 1 ? "s" : ""}
                </div>
              </div>

              <div className="rm-source-pill-list">
                {citationsFiltered.map((c, i) => (
                  <div key={`${idx}-${i}`} className="rm-source-pill-card">
                    <button
                      className="rm-source-pill"
                      onClick={() => openDocument(c.source)}
                      type="button"
                    >
                      <span>{c.source || "Unknown source"}</span>
                      <span className="rm-source-pill-toggle">Open</span>
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      );
    });
  }

  return (
    <div className="rm-app-shell">
      <header className="rm-topbar">
        <div className="rm-topbar-inner">
          <div className="rm-brand">
            <div className="rm-brand-logo-wrap">
              <img src="/ai-ra-logo.png" alt="AI RA" className="rm-brand-logo" />
              <div className="rm-brand-tagline">Offline Research Platform</div>
            </div>
          </div>

          <nav className="rm-nav" aria-label="Primary navigation">
            <button
              className={`rm-nav-button ${page === "assistant" ? "active" : ""}`}
              onClick={() => setPage("assistant")}
            >
              <span className="rm-nav-icon" aria-hidden="true">◉</span>
              <span>Assistant</span>
            </button>

            <button
              className={`rm-nav-button ${page === "atlas" ? "active" : ""}`}
              onClick={() => setPage("atlas")}
            >
              <span className="rm-nav-icon" aria-hidden="true">◇</span>
              <span>Paper Map</span>
            </button>

            <button
              className={`rm-nav-button ${page === "research-experts" ? "active" : ""}`}
              onClick={() => setPage("research-experts")}
            >
              <span className="rm-nav-icon" aria-hidden="true">⌘</span>
              <span>Research Experts</span>
            </button>

            <button
              className={`rm-nav-button ${page === "human-activity" ? "active" : ""}`}
              onClick={() => {
                setPage("human-activity");
                loadHumanActivity();
              }}
            >
              <span className="rm-nav-icon" aria-hidden="true">▣</span>
              <span>Human Review</span>
            </button>
          </nav>

          <div className="rm-topbar-right">
            <div className="rm-index-status" title="Indexed research sources">
              <span className="rm-index-status-dot" />
              <span>{kbCountLabel} indexed</span>
            </div>

            <button
              className="rm-button rm-button-topbar"
              onClick={refreshKbSources}
              disabled={kbLoading}
            >
              <span aria-hidden="true">↻</span>
              {kbLoading ? "Refreshing..." : "Refresh"}
            </button>
          </div>
        </div>
      </header>

      {kbError && <div className="rm-banner-error">{kbError}</div>}

      <main className="rm-main">
        {page === "research-experts" ? (
          <ResearchExperts
            selectedSources={selectedSources}
            onOpenDocument={openResearchExpertDocument}
            onActivateExpert={activateResearchExpert}
            onGoToAssistant={() => setPage("assistant")}
          />
        ) : page === "human-activity" ? (
          <section className="rm-page rm-human-activity-page">

            <div className="rm-page-header">
              <div>
                <h1>Human Review</h1>
                <p>
                  Review how human judgement has been used to evaluate and improve
                  AI-generated research answers.
                </p>
              </div>

              <button
                className="rm-button rm-button-secondary"
                onClick={loadHumanActivity}
                disabled={humanActivityLoading}
              >
                {humanActivityLoading ? "Refreshing..." : "Refresh activity"}
              </button>
            </div>

            {humanActivityError && (
              <div className="rm-banner-error">
                {humanActivityError}
              </div>
            )}

            {humanActivityLoading && !humanActivity ? (
              <div className="rm-card rm-human-activity-empty">
                <div className="rm-loading-state">
                  Loading human activity...
                </div>
              </div>
            ) : humanActivity ? (
              <>
                <div className="rm-human-activity-intro rm-card">
                  <div className="rm-human-activity-intro-title">
                    Human review and improvement
                  </div>

                  <div className="rm-human-activity-intro-text">
                    This record shows how AI-generated research answers were reviewed,
                    corrected and checked against evidence. It provides a transparent
                    record of human engagement with the AI.
                  </div>
                </div>

                <div className="rm-human-activity-stats">

                  <div className="rm-card rm-human-stat-card">
                    <div className="rm-human-stat-label">
                      Questions asked
                    </div>
                    <div className="rm-human-stat-value">
                      {humanActivity.summary?.total_questions ?? 0}
                    </div>
                  </div>

                  
                  

                  <div className="rm-card rm-human-stat-card">
                    <div className="rm-human-stat-label">
                      Answers corrected
                    </div>
                    <div className="rm-human-stat-value">
                      {humanActivity.summary?.total_corrections ?? 0}
                    </div>
                  </div>

                  <div className="rm-card rm-human-stat-card">
                    <div className="rm-human-stat-label">
                      Evidence-supported
                    </div>
                    <div className="rm-human-stat-value rm-human-stat-supported">
                      {humanActivity.summary?.supported_corrections ?? 0}
                    </div>
                  </div>

                  <div className="rm-card rm-human-stat-card">
                    <div className="rm-human-stat-label">
                      Review suggested
                    </div>
                    <div className="rm-human-stat-value rm-human-stat-review">
                      {humanActivity.summary?.review_required ?? 0}
                    </div>
                  </div>

                </div>

                <div className="rm-human-activity-context-summary">

                  <span>
                    <strong>
                      {humanActivity.summary?.expert_corrections ?? 0}
                    </strong>{" "}
                    Research Expert intervention
                    {(humanActivity.summary?.expert_corrections ?? 0) !== 1 ? "s" : ""}
                  </span>

                  <span className="rm-human-context-summary-divider">
                    •
                  </span>

                  <span>
                    <strong>
                      {humanActivity.summary?.assistant_corrections ?? 0}
                    </strong>{" "}
                    General Assistant intervention
                    {(humanActivity.summary?.assistant_corrections ?? 0) !== 1 ? "s" : ""}
                  </span>

                </div>

                <div className="rm-card rm-human-activity-list-card">

                  <div className="rm-section-heading">
                    <div>
                      <h2>Recent human contributions</h2>
                      <p>
                        Corrections and improvements made to AI-generated answers.
                      </p>
                    </div>
                  </div>

                  {humanActivity.recent_corrections?.length > 0 ? (
                    <div className="rm-human-activity-list">

                      {humanActivity.recent_corrections.map((item) => (
                        <div
                          key={item.id}
                          className={`rm-human-activity-item ${correctionIsSupported(item) ? 'supported' : 'unsupported'}`}
                        >

                          {/* Human intervention context */}
                          <div className="rm-human-activity-context-row">

                            {item.context_type === "research_expert" ? (
                              <div className="rm-human-context rm-human-context-expert">

                                <span className="rm-human-context-type">
                                  Research Expert
                                </span>

                                <span className="rm-human-context-divider">
                                  •
                                </span>

                                <span className="rm-human-context-name">
                                  {item.expert_name || "Unnamed Research Expert"}
                                </span>

                              </div>
                            ) : (
                              <div className="rm-human-context rm-human-context-assistant">

                                <span className="rm-human-context-type">
                                  General Research Assistant
                                </span>

                              </div>
                            )}

                          </div>


                          <div className="rm-human-activity-item-header">

                            <div className="rm-human-activity-question">
                              {item.question}
                            </div>

                            <div
                              className={
                                correctionIsSupported(item)
                                  ? "rm-badge-success"
                                  : "rm-badge-warning"
                              }
                            >
                              {correctionIsSupported(item)
                                ? "Evidence-supported"
                                : "Review suggested"}
                            </div>

                          </div>

                          <div className="rm-human-activity-comparison">

                            <div className="rm-human-activity-answer">
                              <div className="rm-human-activity-label">
                                Original AI answer
                              </div>

                              <div className="rm-human-activity-text">
                                {item.original_answer}
                              </div>
                            </div>

                            <div className="rm-human-activity-answer rm-human-activity-corrected">
                              <div className="rm-human-activity-label">
                                Human-corrected answer
                              </div>

                              <div className="rm-human-activity-text">
                                {item.corrected_answer}
                              </div>
                            </div>

                          </div>

                          <div className="rm-human-activity-rationale">

                            <div className="rm-human-activity-label">
                              Correction rationale
                            </div>

                            <div className="rm-human-activity-text">
                              {item.rationale ||
                                "No correction rationale was provided."}
                            </div>

                          </div>

                          <div className="rm-human-activity-support">

                            <div className="rm-human-activity-label">
                              Evidence review
                            </div>

                            <div className="rm-human-activity-text">
                              {item.support_note ? item.support_note.replace(/\(.*support score.*?\)/i, '').trim() : "No additional evidence review note was recorded."}
                            </div>

                          </div>

                          <div className="rm-human-activity-footer">

                            <div className="rm-human-activity-date">
                              {item.created_at
                                ? new Date(item.created_at).toLocaleString()
                                : ""}
                            </div>

                            {item.context_type === "research_expert" && (
                              <div className="rm-human-activity-provenance">
                                Expert interaction #{item.expert_message_id}
                              </div>
                            )}

                          </div>

                        </div>
                      ))}

                    </div>
                  ) : (
                    <div className="rm-human-activity-empty">
                      No human corrections have been recorded yet.
                    </div>
                  )}

                </div>
              </>
            ) : (
              <div className="rm-card rm-human-activity-empty">
                No human activity data is available yet.
              </div>
            )}

          </section>
        ) : page === "atlas" ? (
          <GraphView refreshKey={libraryRefreshKey} />
        ) : (
          <section className={`rm-assistant-layout ${selectedDocument ? "rm-assistant-layout-3col" : "rm-assistant-layout-2col"}`}>
            <KnowledgeBase
              onOpenDocument={openDocument}
              selectedSources={selectedSources}
              onSelectedSourcesChange={(next) => {
                setSelectedSources(next);

                if (activeExpert) {
                  setActiveExpert(null);
                }
              }}
              refreshKey={libraryRefreshKey}
            />

            <div className="rm-assistant-main">
              <div className="rm-hero">
                <div>
                  <h1>
                    {activeExpert
                      ? `Ask ${activeExpert.name}`
                      : "Your Personal AI Research Assistant"}
                  </h1>

                  <p>
                    {activeExpert
                      ? "Ask grounded questions using only this Research Expert's saved research sources"
                      : "Explore, compare and analyse your research library with source-grounded AI support"}
                  </p>
                </div>
              </div>

              {activeExpert && (
                <div className="rm-active-expert-banner">
                  <div className="rm-expert-symbol" aria-hidden="true">
                    <svg viewBox="0 0 48 48" role="img">
                      <circle cx="24" cy="15" r="7" fill="none" stroke="currentColor" strokeWidth="2.2" />
                      <path d="M11 37c1.8-8.4 6.2-12.4 13-12.4S35.2 28.6 37 37" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" />
                      <circle cx="38" cy="12" r="3" fill="none" stroke="currentColor" strokeWidth="2" />
                      <circle cx="41" cy="24" r="3" fill="none" stroke="currentColor" strokeWidth="2" />
                      <path d="M30.5 13.5 35 12.5M33 19.5l5.2 2.8" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
                    </svg>
                  </div>
                  <div className="rm-active-expert-copy">
                    <div className="rm-active-expert-label">
                      Active Research Expert
                    </div>

                    <div className="rm-active-expert-name">
                      {activeExpert.name}
                    </div>

                    <div className="rm-active-expert-description">
                      Questions are restricted to this Expert's saved research sources.
                    </div>
                  </div>

                  <div className="rm-active-expert-actions">
                    <button
                      type="button"
                      className="rm-button rm-button-secondary rm-button-small"
                      onClick={() => setPage("research-experts")}
                    >
                      View Expert
                    </button>

                    <button
                      type="button"
                      className="rm-button rm-button-ghost rm-button-small"
                      onClick={leaveResearchExpert}
                    >
                      Exit Expert
                    </button>
                  </div>
                </div>
              )}
              

              <div className="rm-scope-banner">
                {activeExpert
                  ? `Expert knowledge boundary: ${selectedSources.length} saved research source${selectedSources.length !== 1 ? "s" : ""}`
                  : selectedSources.length === 0
                  ? "Search scope: all indexed documents"
                  : `Search scope: ${selectedSources.length} selected document${selectedSources.length > 1 ? "s" : ""}`}
              </div>

              <div className="rm-chat-panel">{renderMessages()}</div>

              {loading && (
                <div className="rm-loading-state">
                  AI RA is reviewing the selected research sources and preparing a grounded response...
                </div>
              )}

              
              <div className="rm-composer-wrap">
                <div className="rm-composer-tools">
                  <button
                    type="button"
                    className="rm-composer-plus"
                    onClick={() => {
                      setShowComposerMenu((v) => !v);
                      setShowUploadPanel(false);
                      setShowAdvancedPanel(false);
                    }}
                    title="More actions"
                    aria-label="More actions"
                  >
                    +
                  </button>

                  {showComposerMenu && (
                    <div className="rm-composer-menu">
                      <button
                        type="button"
                        className="rm-composer-menu-item"
                        onClick={() => {
                          setShowUploadPanel(true);
                          setShowAdvancedPanel(false);
                          setShowComposerMenu(false);
                        }}
                      >
                        Add documents
                      </button>

                      <button
                        type="button"
                        className="rm-composer-menu-item"
                        onClick={() => {
                          setShowAdvancedPanel(true);
                          setShowUploadPanel(false);
                          setShowComposerMenu(false);
                        }}
                      >
                        Advanced settings
                      </button>
                    </div>
                  )}

                  {showUploadPanel && (
                    <div className="rm-composer-popover">
                      <div className="rm-composer-popover-title">Add documents</div>

                      <input
                        className="rm-file-input"
                        type="file"
                        accept=".txt,.pdf,.docx"
                        onChange={(e) => setSelectedUploadFile(e.target.files?.[0] || null)}
                      />

                      {selectedUploadFile && (
                        <div className="rm-inline-note rm-library-selected-file" title={selectedUploadFile.name}>
                          Selected: <strong>{selectedUploadFile.name}</strong>
                        </div>
                      )}

                      <div className="rm-composer-popover-actions">
                        <button
                          className="rm-button rm-button-primary rm-button-small"
                          onClick={uploadDocumentFromAssistant}
                          disabled={!selectedUploadFile || uploadingFile}
                        >
                          {uploadingFile ? "Uploading..." : "Upload"}
                        </button>

                        <button
                          className="rm-button rm-button-secondary rm-button-small"
                          onClick={closeUploadPanel}
                          disabled={uploadingFile}
                        >
                          Close
                        </button>
                      </div>

                      {uploadMessage && <div className="rm-inline-note">{uploadMessage}</div>}
                    </div>
                  )}

                  {showAdvancedPanel && (
                    <div className="rm-composer-popover rm-composer-popover-settings">
                      <div className="rm-composer-popover-title">Advanced settings</div>

                      <div className="rm-field">
                        <label>Number of sources to search</label>
                        <input
                          type="number"
                          value={topK}
                          min={1}
                          max={10}
                          onChange={(e) => setTopK(Number(e.target.value))}
                        />
                      </div>

                      <div className="rm-field">
                        <label>Answer style</label>
                        <select value={mode} onChange={(e) => setMode(e.target.value)}>
                          <option value="normal">Answer</option>
                          <option value="quotes_only">Quotes only</option>
                        </select>
                      </div>

                      <div className="rm-field">
                        <label className="rm-checkbox rm-checkbox-inline">
                          <input
                            type="checkbox"
                            checked={showLowConfidence}
                            onChange={(e) => setShowLowConfidence(e.target.checked)}
                          />
                          <span>Show lower-confidence sources</span>
                        </label>
                      </div>

                      <div className="rm-field">
                        <label>Source strictness</label>
                        <input
                          type="number"
                          step="0.05"
                          min="0"
                          max="2"
                          value={maxDistance}
                          onChange={(e) => setMaxDistance(Number(e.target.value))}
                          disabled={showLowConfidence}
                        />
                        <div className="rm-field-help"> 
                          Lower = broader results, higher = stricter matching. 
                        </div>
                      </div>

                      <div className="rm-composer-popover-actions">
                        <button
                          className="rm-button rm-button-secondary rm-button-small"
                          onClick={() => setShowAdvancedPanel(false)}
                        >
                          Close
                        </button>
                      </div>
                    </div>
                  )}
                </div>

                <div className="rm-composer">
                  <input
                    value={question}
                    onChange={(e) => setQuestion(e.target.value)}
                    placeholder="Ask AI RA about your research..."
                    className="rm-composer-input"
                    onKeyDown={(e) => {
                      if (e.key === "Enter") sendQuestion();
                    }}
                  />
                  <button
                    onClick={sendQuestion}
                    disabled={loading}
                    className="rm-button rm-button-primary"
                  >
                    {loading ? "Thinking..." : "Send"}
                  </button>
                </div>
              </div>

            </div>

            {selectedDocument && (
              <aside className={`rm-doc-viewer ${viewerExpanded ? "rm-doc-viewer-expanded" : ""}`}>
                <div className="rm-doc-viewer-head">
                  <div>
                    <div className="rm-doc-viewer-title">Document Viewer</div>
                    <div className="rm-doc-viewer-subtitle">
                      {selectedDocument}
                    </div>
                  </div>

                  <div className="rm-doc-viewer-actions">
                    <button
                      className="rm-button rm-button-ghost rm-button-small"
                      onClick={() => setViewerExpanded((v) => !v)}
                    >
                      {viewerExpanded ? "Reduce" : "Expand"}
                    </button>

                    <button
                      className="rm-button rm-button-ghost rm-button-small"
                      onClick={() => {
                        setViewerExpanded(false);
                        closeDocumentViewer();
                      }}
                    >
                      Close
                    </button>
                  </div>
                </div>

                {documentLoading ? (
                  <div className="rm-empty-state">Opening document...</div>
                ) : documentError ? (
                  <div className="rm-log-banner rm-log-error">{documentError}</div>
                ) : documentPreview?.type === "pdf" ? (
                  <div className="rm-doc-frame-wrap">
                    <iframe
                      title={documentPreview.source}
                      src={documentPreview.url}
                      className="rm-doc-frame"
                    />
                  </div>
                ) : documentPreview?.type === "docx-html" ? (
                  <div className="rm-doc-html-wrap">
                    <div className="rm-doc-text-head">{documentPreview.source}</div>
                    <div
                      className="rm-doc-html"
                      dangerouslySetInnerHTML={{ __html: documentPreview.html }}
                    />
                  </div>
                ) : documentPreview ? (
                  <div className="rm-doc-text-wrap">
                    <div className="rm-doc-text-head">{documentPreview.source}</div>
                    <pre className="rm-doc-text">{documentPreview.text}</pre>
                  </div>
                ) : null}
              </aside>
            )}
          </section>
        )}
      </main>

      {editingIndex !== null && (
        <div className="rm-modal-overlay">
          <div className="rm-modal">
            <div className="rm-modal-title">Answer Modification</div>
            <div className="rm-modal-subtitle">
              Save a corrected version for this exact question while keeping evidence-aware review.
            </div>

            <textarea
              value={editText}
              onChange={(e) => setEditText(e.target.value)}
              rows={10}
              className="rm-textarea"
            />

            <input
              value={editNote}
              onChange={(e) => setEditNote(e.target.value)}
              placeholder="Optional note about why this correction is needed"
              className="rm-input"
            />

            <div className="rm-modal-actions">
              <button
                onClick={closeEdit}
                className="rm-button rm-button-secondary"
                disabled={savingEdit}
              >
                Cancel
              </button>

              <button
                onClick={saveCorrection}
                className="rm-button rm-button-primary"
                disabled={savingEdit}
              >
                {savingEdit ? "Saving..." : "Save correction"}
                
              </button>
            </div>
          </div>
        </div>
      )}

      {supportReview !== null && (
        <div className="rm-modal-overlay">
          <div className="rm-modal">
            <div className="rm-modal-title">
              {supportReview.step === "confirm" ? "Save Corrected Answer" : "Warning: Low Evidence Support"}
            </div>

            <div className="rm-modal-subtitle">
              {supportReview.step === "confirm"
                ? "You are about to save this edited answer as the preferred response for this exact question."
                : "The system found weak evidence support for this edited answer. Please review it carefully before saving."}
            </div>

            <div
              className={`rm-log-banner ${
                supportReview.step === "warn" ? "rm-log-error" : ""
              }`}
            >
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <strong>{supportReview.step === "warn" ? "⚠ Support score:" : "Support score:"}</strong>
                <span>{supportReview.supportCheck.score.toFixed(2)}</span>
              </div>
              <div style={{ marginTop: 6 }}>{supportReview.supportCheck.reason}</div>
            </div>

            <div className="rm-modal-actions">
              <button
                onClick={closeSupportReview}
                className="rm-button rm-button-secondary"
                disabled={savingEdit}
              >
                Cancel
              </button>

              {supportReview.step === "confirm" ? (
                <button
                  onClick={() => confirmSaveCorrection(false)}
                  className="rm-button rm-button-primary"
                  disabled={savingEdit}
                >
                  Continue
                </button>
              ) : (
                <button
                  onClick={() => confirmSaveCorrection(true)}
                  className="rm-button rm-button-primary"
                  disabled={savingEdit}
                >
                  Save anyway
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}




