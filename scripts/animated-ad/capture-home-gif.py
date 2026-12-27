#!/usr/bin/env python3
"""Exporte l’animation de la page d’accueil en GIF carré de 480 × 480.

Prérequis : Hugo, FFmpeg, et Playwright avec Chromium.
    python3 -m pip install playwright
    python3 -m playwright install chromium

Par défaut, le GIF est écrit dans static/images. Un GIF existant est remplacé
une fois la nouvelle capture terminée.

Exemples depuis la racine du dépôt :
    python3 scripts/animated-ad/capture-home-gif.py
    python3 scripts/animated-ad/capture-home-gif.py --animation voeux
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import tempfile
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from time import monotonic, sleep


ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = ROOT / "static" / "images"
SIZE = 480
FPS = 10
FRAME_COUNT = 54
CLICK_FRAME = 19
ANIMATIONS = {
    "noel": ("christmas", "2026-12-23T12:00:00+01:00"),
    "voeux": ("new-year", "2026-12-31T12:00:00+01:00"),
}


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass


def capture_frames(url: str, animation: str, frames: Path) -> None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            page = browser.new_page(
                viewport={"width": SIZE, "height": SIZE},
                device_scale_factor=1,
                reduced_motion="no-preference",
            )
            page.goto(url, wait_until="domcontentloaded")
            page.locator("body > .home-christmas__overlay").wait_for(state="attached")
            controls = page.locator(".home-christmas__controls")
            page.keyboard.press("l")
            controls.wait_for(state="visible")
            select = controls.locator("select")
            select.select_option("none")
            page.evaluate("document.fonts.ready")
            hero = page.locator("#landing-hero-background img")
            hero.evaluate("(image) => image.decode()")

            select.select_option(animation)
            page.keyboard.press("l")
            controls.wait_for(state="hidden")
            greeting = page.locator(".home-christmas__greeting")
            greeting.wait_for(state="visible")

            start = monotonic()
            for index in range(FRAME_COUNT):
                remaining = start + index / FPS - monotonic()
                if remaining > 0:
                    sleep(remaining)
                if index == CLICK_FRAME:
                    greeting.dispatch_event("click")
                # Déplace la toile Spider dans la partie visible du décor.
                progress = index / (FRAME_COUNT - 1)
                page.mouse.move(SIZE * (0.2 + 0.6 * progress), SIZE * 0.72)
                page.screenshot(path=frames / f"{index:03d}.png")

            if not page.locator(".home-christmas[data-text-effects]").count():
                raise RuntimeError("L’animation des textes n’a pas suivi le feu de Bengale.")
        finally:
            browser.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--animation", choices=ANIMATIONS, default="noel", help="noel (par défaut) ou voeux")
    parser.add_argument("--output", type=Path, help="Chemin du GIF à remplacer ou à créer (par défaut dans static/images)")
    args = parser.parse_args()

    for command in ("hugo", "ffmpeg"):
        if not shutil.which(command):
            parser.error(f"{command} doit être installé et accessible dans le PATH.")

    output = (args.output or OUTPUT_DIR / f"microclub-{args.animation}.gif").resolve()
    if output.suffix.lower() != ".gif":
        parser.error("Le fichier de sortie doit se terminer par .gif.")
    if not output.parent.is_dir():
        parser.error(f"Le dossier de sortie n’existe pas : {output.parent}")
    if output.is_dir():
        parser.error(f"Le chemin de sortie désigne un dossier : {output}")

    animation, clock = ANIMATIONS[args.animation]
    with tempfile.TemporaryDirectory(prefix="microclub-gif-") as work:
        work = Path(work)
        site = work / "site"
        frames = work / "frames"
        frames.mkdir()
        handler = partial(QuietHandler, directory=str(site))
        with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            url = f"http://127.0.0.1:{server.server_port}/"
            subprocess.run(
                ["hugo", "--clock", clock, "--baseURL", url, "--destination", str(site), "--quiet"],
                cwd=ROOT,
                check=True,
            )
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                capture_frames(url, animation, frames)
            finally:
                server.shutdown()
                thread.join()

        # Encode à côté de la destination pour ne remplacer le GIF qu’après un encodage réussi.
        with tempfile.TemporaryDirectory(prefix=".microclub-gif-", dir=output.parent) as staging:
            generated = Path(staging) / output.name
            subprocess.run(
                [
                    "ffmpeg", "-hide_banner", "-loglevel", "error", "-n",
                    "-framerate", str(FPS), "-i", str(frames / "%03d.png"),
                    "-filter_complex",
                    "[0:v]split[frames][colors];[colors]palettegen=stats_mode=diff[palette];"
                    "[frames][palette]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle",
                    "-loop", "0", str(generated),
                ],
                check=True,
            )
            generated.replace(output)

    print(f"{output} — {SIZE} × {SIZE}, {FRAME_COUNT / FPS:g} s, {output.stat().st_size / 1024**2:.1f} Mio")


if __name__ == "__main__":
    try:
        main()
    except ModuleNotFoundError as error:
        if error.name != "playwright":
            raise
        raise SystemExit("Installe Playwright avec python3 -m pip install playwright.") from error
