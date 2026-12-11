document.querySelector('#profile-form')?.addEventListener('submit', async event => {
  event.preventDefault();
  const form = event.currentTarget;
  if (!form.reportValidity()) return;
  const button = form.querySelector('button[type="submit"]');
  button.disabled = true;
  try {
    const result = await sendJson('/api/profile', Object.fromEntries(new FormData(form)));
    toast(result.message);
    setTimeout(() => location.reload(), 700);
  } catch (error) {
    toast(error.message);
  } finally {
    button.disabled = false;
  }
});
