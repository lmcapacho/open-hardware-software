(() => {
  const link = document.querySelector('.image-frame');
  const dialog = document.querySelector('.image-dialog');
  if (!link || !dialog || typeof dialog.showModal !== 'function') return;

  link.addEventListener('click', event => {
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    dialog.querySelector('img').src = link.href;
    dialog.showModal();
    dialog.querySelector('.dialog-close').focus();
  });
  dialog.querySelector('.dialog-close').addEventListener('click', () => dialog.close());
  dialog.addEventListener('click', event => {
    if (event.target === dialog) dialog.close();
  });
})();
