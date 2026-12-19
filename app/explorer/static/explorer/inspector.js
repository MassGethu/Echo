// Plays the strip, moves the playhead, and steps with the arrow keys.
(() => {
  const strip = document.getElementById('strip');
  let toggle = null;
  if (strip) {
    const button = document.getElementById('play'), head = strip.querySelector('.playhead');
    const [start, end] = strip.dataset.span.split(' ').map(Number);
    const audio = new Audio();
    let loading = false;
    // Loaded whole on first play: the server sends no byte ranges, and a blob can be sought freely.
    const load = async () => {
      const reply = await fetch(strip.dataset.clip);
      if (!reply.ok) throw new Error(reply.status);
      audio.src = URL.createObjectURL(await reply.blob());
      audio.currentTime = Math.max(0, Number(strip.dataset.from) - start);
    };
    const follow = () => {
      head.hidden = false;
      head.style.left = 100 * audio.currentTime / (end - start) + '%';
      if (!audio.paused) requestAnimationFrame(follow);
    };
    toggle = async () => {
      if (loading) return;
      if (!audio.paused) return audio.pause();
      try {
        loading = true;
        if (!audio.src) await load();
        await audio.play();
      } catch (error) {
        button.textContent = "Can't play this file";
      } finally { loading = false; }
    };
    audio.onplay = () => { button.textContent = 'Pause'; follow(); };
    audio.onpause = () => { button.textContent = 'Play'; };
    button.onclick = toggle;
  }
  addEventListener('keydown', e => {
    if (e.metaKey || e.ctrlKey || e.altKey || e.target.closest('input, button, summary, a')) return;
    const link = { ArrowLeft: 'previous', ArrowRight: 'next' }[e.key];
    if (link) document.getElementById(link)?.click();
    if (e.key === ' ' && toggle) { e.preventDefault(); toggle(); }
  });
})();
