
(() => {
    const audio = document.getElementById("localguessr-music");
    const toggle = document.getElementById("music-toggle");
    const icon = document.getElementById("music-icon");
    const label = document.getElementById("music-label");
    const volume = document.getElementById("music-volume");

    if (!audio || !toggle || !volume) return;

    const savedVolume = localStorage.getItem("lg_music_volume");
    const savedEnabled = localStorage.getItem("lg_music_enabled") === "true";

    audio.volume = savedVolume === null ? 0.25 : Number(savedVolume);
    volume.value = Math.round(audio.volume * 100);

    function updatePlayer() {
        const playing = !audio.paused;
        icon.textContent = playing ? "♫" : "♪";
        label.textContent = playing ? "Music on" : "Music off";
        toggle.setAttribute(
            "aria-label",
            playing ? "Pause background music" : "Play background music"
        );
    }

    async function startMusic() {
        try {
            await audio.play();
            localStorage.setItem("lg_music_enabled", "true");
            updatePlayer();
        } catch (error) {
            label.textContent = "Tap to play";
            updatePlayer();
        }
    }

    toggle.addEventListener("click", async () => {
        if (audio.paused) {
            await startMusic();
        } else {
            audio.pause();
            localStorage.setItem("lg_music_enabled", "false");
            updatePlayer();
        }
    });

    volume.addEventListener("input", () => {
        audio.volume = Number(volume.value) / 100;
        localStorage.setItem("lg_music_volume", String(audio.volume));
    });

    audio.addEventListener("play", updatePlayer);
    audio.addEventListener("pause", updatePlayer);

    if (savedEnabled) {
        startMusic();
    } else {
        updatePlayer();
    }
})();
