/**
 * chatService.js — Dedicated chat API & state utility for Nestro AI.
 * Keeps network calls, loading state, and error handling separate from UI rendering.
 */
window.NestroChatService = (() => {
  let isLoading = false;

  async function sendMessage({ sessionId, text, imageBase64, onLoadingChange }) {
    const cleanText = (text || '').trim();
    if (!cleanText && !imageBase64) return { skipped: true };
    if (isLoading) return { skipped: true };

    isLoading = true;
    if (onLoadingChange) onLoadingChange(true);

    try {
      let res;
      if (imageBase64) {
        res = await fetch('/api/diagnose-image', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ image_base64: imageBase64, prompt: cleanText })
        });
      } else if (sessionId) {
        res = await fetch('/api/feedback', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ session_id: sessionId, feedback: cleanText })
        });
      } else {
        res = await fetch('/api/start', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ problem: cleanText })
        });
      }
      return await res.json();
    } finally {
      isLoading = false;
      if (onLoadingChange) onLoadingChange(false);
    }
  }

  return {
    sendMessage,
    getIsLoading: () => isLoading
  };
})();
