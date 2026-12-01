"""Smoke and unit tests for tmux-shot."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from PIL import Image

from tmux_shot import __version__
from tmux_shot.ansi import parse as parse_ansi
from tmux_shot.config import load_config
from tmux_shot.fonts import load_fonts
from tmux_shot.layout import char_display_width, compute as compute_layout
from tmux_shot.renderer import render
from tmux_shot.themes import ONE_HALF_DARK, ONE_HALF_LIGHT, get_theme, parse_hex_color


def test_ansi_parses_standard_256_truecolor_and_styles() -> None:
    text = (
        "\x1b[1;31merr\x1b[0m "
        "\x1b[38;5;71mgreen\x1b[0m "
        "\x1b[38;2;97;175;239mblue\x1b[0m "
        "\x1b[3;4;9mfmt\x1b[0m"
    )
    spans = parse_ansi(text, palette=ONE_HALF_DARK.palette)
    styled = [s for s in spans if s.text.strip()]
    assert styled[0].text == "err"
    assert styled[0].style.bold is True
    assert styled[0].style.fg == ONE_HALF_DARK.palette[1]
    assert styled[1].text == "green"
    assert styled[1].style.fg == (95, 175, 95)
    assert styled[2].text == "blue"
    assert styled[2].style.fg == (97, 175, 239)
    assert styled[3].text == "fmt"
    assert styled[3].style.italic is True
    assert styled[3].style.underline is True
    assert styled[3].style.strikethrough is True


def test_layout_handles_cjk_double_width_and_tabs() -> None:
    assert char_display_width("A") == 1
    assert char_display_width("中") == 2
    spans = parse_ansi("a\tb\n中文12")
    layout = compute_layout(spans, tab_width=4)
    assert layout.total_lines == 2
    assert layout.lines[0].total_width == 5  # 'a   b'
    assert layout.lines[1].total_width == 6  # 2 + 2 + 1 + 1
    assert layout.max_width == 6


def test_themes_and_config_override() -> None:
    assert get_theme("one-half-dark") == ONE_HALF_DARK
    assert get_theme("one-half-light") == ONE_HALF_LIGHT
    assert parse_hex_color("#282c34") == (40, 44, 52)
    cfg = load_config({"theme": "one-half-light", "scale": 1, "padding": 12})
    assert cfg.theme == "one-half-light"
    assert cfg.scale == 1
    assert cfg.padding == 12


def test_render_pipeline_and_cli_smoke(tmp_path: Path) -> None:
    sample = "\x1b[1;32m✓\x1b[0m 接口网关 \x1b[38;2;97;175;239mready\x1b[0m ⏺\n"
    spans = parse_ansi(sample, palette=ONE_HALF_DARK.palette)
    layout = compute_layout(spans)
    fonts = load_fonts(None, 32)
    img = render(layout, ONE_HALF_DARK, fonts, padding=20, line_height=1.0, scale=2)
    assert img.width > 40
    assert img.height > 40

    for theme_flag, name in [("--theme=one-half-dark", "dark.png"), ("--light", "light.png")]:
        out = tmp_path / name
        res = subprocess.run(
            [sys.executable, "-m", "tmux_shot", theme_flag, "-o", str(out)],
            input=sample,
            text=True,
            capture_output=True,
            check=True,
        )
        assert str(out) in res.stdout
        assert out.exists() and out.stat().st_size > 200
        with Image.open(out) as loaded:
            assert loaded.format == "PNG"
            assert loaded.width > 40 and loaded.height > 40


def test_version_flag() -> None:
    res = subprocess.run(
        [sys.executable, "-m", "tmux_shot", "--version"],
        text=True,
        capture_output=True,
        check=True,
    )
    assert __version__ in res.stdout
