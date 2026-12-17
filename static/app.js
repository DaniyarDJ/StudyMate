document.querySelectorAll('input[type="datetime-local"]').forEach((el) => {
  const offsetMs = new Date().getTimezoneOffset() * 60000;
  const localDate = new Date(Date.now() - offsetMs);
  el.min = localDate.toISOString().slice(0, 16);
});

document.querySelectorAll('form').forEach((form) => {
  form.addEventListener('submit', (e) => {
    if (form.dataset.confirm && !confirm(form.dataset.confirm)) {
      e.preventDefault();
    }
  });
});
const chatFeed = document.getElementById('chatFeed');
if (chatFeed) { chatFeed.scrollTop = chatFeed.scrollHeight; }
