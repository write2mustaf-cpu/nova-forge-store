// Small progressive enhancement for the public catalog.
document.querySelectorAll(".app-card").forEach((card, index) => {
  card.style.animation = `rise .35s ${Math.min(index * 0.02, 0.3)}s both`;
});

const style = document.createElement("style");
style.textContent = "@keyframes rise{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}";
document.head.appendChild(style);
