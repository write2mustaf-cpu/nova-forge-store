const reviewForm = document.getElementById("review-form");
const reviewStatus = document.getElementById("review-status");

if (reviewForm) {
  reviewForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = reviewForm.querySelector("button[type=submit]");
    const data = new FormData(reviewForm);
    button.disabled = true;
    button.textContent = "جارٍ الإرسال…";
    reviewStatus.textContent = "";
    try {
      const response = await fetch(`/api/v1/apps/${reviewForm.dataset.slug}/reviews`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          author: data.get("author") || "زائر",
          rating: Number(data.get("rating")),
          comment: data.get("comment") || "",
        }),
      });
      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        throw new Error(payload.detail || "تعذّر إرسال التقييم");
      }
      window.location.reload();
    } catch (error) {
      reviewStatus.textContent = error.message;
      reviewStatus.classList.add("error");
      button.disabled = false;
      button.textContent = "إرسال التقييم";
    }
  });
}
