function reopen() {
  if (navigator.onLine) location.reload()
}

window.addEventListener('online', reopen)
