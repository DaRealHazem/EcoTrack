const aiButton = document.querySelector("#ai-button");
const aiStatus = document.querySelector("#ai-status");
const aiResult = document.querySelector("#ai-result");
const aiResultText = document.querySelector("#ai-result-text");
const aiMetric = document.querySelector("#ai-metric");
const feedbackActions = document.querySelector("#feedback-actions");
const csrfToken = document.querySelector("#csrf-form [name=csrfmiddlewaretoken]")?.value;

if (aiButton) {
  let latestLatency = null;
  aiButton.addEventListener("click", async () => {
    aiButton.disabled = true;
    aiButton.setAttribute("aria-busy", "true");
    aiStatus.textContent = "Le conseil est en cours de génération…";
    aiStatus.className = "ai-status";
    aiResult.hidden = true;
    feedbackActions.hidden = true;
    const started = performance.now();
    try {
      const response = await fetch(aiButton.dataset.url, {
        method: "POST",
        headers: { "X-CSRFToken": csrfToken, "Accept": "application/json" },
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || "Impossible de générer le conseil.");
      latestLatency = Math.max(0, Math.round(performance.now() - started));
      aiResultText.textContent = payload.recommendation;
      aiMetric.textContent = `Temps de réponse : ${payload.latency_ms} ms côté service (environ ${latestLatency} ms côté navigateur).`;
      aiResult.hidden = false;
      feedbackActions.hidden = false;
      aiStatus.textContent = "Votre conseil est prêt.";
    } catch (error) {
      aiStatus.textContent = error.message || "Une erreur est survenue. Réessayez.";
      aiStatus.className = "ai-status error";
    } finally {
      aiButton.disabled = false;
      aiButton.removeAttribute("aria-busy");
    }
  });

  feedbackActions.addEventListener("click", async (event) => {
    const button = event.target.closest("[data-helpful]");
    if (!button || latestLatency === null) return;
    feedbackActions.querySelectorAll("button").forEach((item) => { item.disabled = true; });
    try {
      const response = await fetch(aiButton.dataset.feedbackUrl, {
        method: "POST",
        headers: {
          "X-CSRFToken": csrfToken,
          "Content-Type": "application/json",
          "Accept": "application/json",
        },
        body: JSON.stringify({
          helpful: button.dataset.helpful === "true",
          latency_ms: latestLatency,
        }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || "Votre évaluation n’a pas pu être enregistrée.");
      aiStatus.textContent = payload.message;
      feedbackActions.hidden = true;
    } catch (error) {
      aiStatus.textContent = error.message || "Votre évaluation n’a pas pu être enregistrée.";
      feedbackActions.querySelectorAll("button").forEach((item) => { item.disabled = false; });
    }
  });
}
