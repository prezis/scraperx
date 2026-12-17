"""Tests for YouTube scraper."""

import json
import os
from unittest.mock import MagicMock, patch

import pytest

from scraperx.youtube_scraper import (
    YouTubeResult,
    YouTubeScraper,
    parse_youtube_url,
)

# --- URL parsing ---


class TestParseYoutubeUrl:
    def test_standard(self):
        assert parse_youtube_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"

    def test_short(self):
        assert parse_youtube_url("https://youtu.be/dQw4w9WgXcQ") == "dQw4w9WgXcQ"

    def test_live(self):
        assert parse_youtube_url("https://youtube.com/live/dQw4w9WgXcQ") == "dQw4w9WgXcQ"

    def test_no_www(self):
        assert parse_youtube_url("https://youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"

    def test_invalid(self):
        with pytest.raises(ValueError, match="Not a valid YouTube URL"):
            parse_youtube_url("https://vimeo.com/12345")


# --- Metadata ---

SAMPLE_METADATA = {
    "title": "Test Video",
    "channel": "Test Channel",
    "uploader": "Test Uploader",
    "duration": 300,
}


class TestGetMetadata:
    @patch("scraperx.youtube_scraper.subprocess.run")
    def test_success(self, mock_run):
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout=json.dumps(SAMPLE_METADATA),
        )
        scraper = YouTubeScraper(output_dir="/tmp/test_transcripts")
        meta = scraper.get_metadata("https://youtube.com/watch?v=dQw4w9WgXcQ")
        assert meta["title"] == "Test Video"
        assert meta["duration"] == 300

    @patch("scraperx.youtube_scraper.subprocess.run")
    def test_failure(self, mock_run):
        mock_run.return_value = MagicMock(
            returncode=1,
            stderr="ERROR: Video unavailable",
        )
        scraper = YouTubeScraper(output_dir="/tmp/test_transcripts")
        with pytest.raises(RuntimeError, match="yt-dlp metadata failed"):
            scraper.get_metadata("https://youtube.com/watch?v=invalid")


# --- VTT parsing ---

SAMPLE_VTT = """WEBVTT
Kind: captions
Language: en

00:00:00.000 --> 00:00:02.000
Hello world

00:00:02.000 --> 00:00:04.000
Hello world

00:00:04.000 --> 00:00:06.000
This is a <b>test</b> transcript

00:00:06.000 --> 00:00:08.000
With duplicate lines
"""


class TestParseVtt:
    def test_basic(self, tmp_path):
        vtt_file = tmp_path / "test.vtt"
        vtt_file.write_text(SAMPLE_VTT)
        scraper = YouTubeScraper(output_dir=str(tmp_path))
        result = scraper._parse_vtt(str(vtt_file))
        assert "Hello world" in result
        assert "test transcript" in result
        assert "WEBVTT" not in result
        assert "-->" not in result

    def test_deduplication(self, tmp_path):
        vtt_file = tmp_path / "dup.vtt"
        vtt_file.write_text(SAMPLE_VTT)
        scraper = YouTubeScraper(output_dir=str(tmp_path))
        result = scraper._parse_vtt(str(vtt_file))
        # "Hello world" appears twice consecutively in VTT but should be deduped
        assert result.count("Hello world") == 1


# --- Duration guard ---


class TestDurationGuard:
    @patch("scraperx.youtube_scraper.subprocess.run")
    def test_too_long(self, mock_run):
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout=json.dumps(
                {
                    "title": "Long Video",
                    "channel": "Test",
                    "duration": 7201,  # > 120 min default
                }
            ),
        )
        scraper = YouTubeScraper(output_dir="/tmp/test_transcripts")
        with pytest.raises(ValueError, match="Video too long"):
            scraper.get_transcript("https://youtube.com/watch?v=dQw4w9WgXcQ")


# --- Auto-captions ---


class TestAutoCaption:
    @patch("scraperx.youtube_scraper.subprocess.run")
    def test_success(self, mock_run):
        """Test auto-caption path with mocked yt-dlp."""
        # First call: get_metadata
        meta_result = MagicMock(
            returncode=0,
            stdout=json.dumps({"title": "Test", "channel": "Ch", "duration": 60, "language": "en", "automatic_captions": {"en": [{}]}}),
        )

        # Second call: write-auto-sub (creates a .vtt file in tmpdir)
        def side_effect_sub(cmd, **kwargs):
            # Find the output dir from -o flag
            for i, arg in enumerate(cmd):
                if arg == "-o":
                    out_path = cmd[i + 1]
                    out_dir = os.path.dirname(out_path)
                    video_id = os.path.basename(out_path)
                    vtt_path = os.path.join(out_dir, f"{video_id}.en.vtt")
                    os.makedirs(out_dir, exist_ok=True)
                    with open(vtt_path, "w") as f:
                        f.write("WEBVTT\n\n00:00:00.000 --> 00:00:02.000\nHello auto caption\n")
                    break
            return MagicMock(returncode=0, stdout="", stderr="")

        mock_run.side_effect = [meta_result, side_effect_sub]

        # Second call needs to create the VTT file - use side_effect
        def run_side_effect(cmd, **kwargs):
            if "--dump-json" in cmd:
                return meta_result
            return side_effect_sub(cmd, **kwargs)

        mock_run.side_effect = run_side_effect

        scraper = YouTubeScraper(output_dir="/tmp/test_yt_transcripts")
        result = scraper.get_transcript("https://youtube.com/watch?v=dQw4w9WgXcQ")
        assert result.transcript_method == "auto_captions"
        assert "Hello auto caption" in result.transcript


# --- YouTubeResult dataclass ---


class TestYouTubeResult:
    def test_defaults(self):
        r = YouTubeResult(video_id="abc", title="T", channel="C")
        assert r.duration_seconds == 0
        assert r.transcript == ""
        assert r.transcript_method == ""
        assert r.audio_path is None


# --- GPU Detection Tests ---


class TestWhisperBackendDetection:
    """Test whisper backend auto-detection."""

    def test_detect_faster_whisper_when_installed(self):
        """faster-whisper is installed on this machine."""
        from scraperx.youtube_scraper import _detect_whisper_backend

        result = _detect_whisper_backend()
        # Should detect faster-whisper since it's installed
        assert result in ("faster-whisper", "whisper-cli", "none")

    def test_detect_gpu_returns_tuple(self):
        from scraperx.youtube_scraper import _detect_gpu_for_whisper

        device, compute_type = _detect_gpu_for_whisper()
        assert device in ("cuda", "auto", "cpu")
        assert compute_type in ("float16", "int8")

    def test_scraper_init_sets_backend(self):
        from scraperx.youtube_scraper import YouTubeScraper

        scraper = YouTubeScraper()
        assert scraper.whisper_backend in ("faster-whisper", "whisper-cli", "none")
        assert scraper._device in ("cuda", "auto", "cpu")

    def test_scraper_explicit_backend(self):
        from scraperx.youtube_scraper import YouTubeScraper

        scraper = YouTubeScraper(whisper_backend="whisper-cli")
        assert scraper.whisper_backend == "whisper-cli"

    def test_scraper_no_backend_raises_on_transcribe(self, tmp_path):
        from scraperx.youtube_scraper import YouTubeScraper

        scraper = YouTubeScraper(whisper_backend="none")
        import pytest

        with pytest.raises(RuntimeError, match="No whisper backend"):
            scraper._whisper_transcribe(str(tmp_path / "fake.mp3"))


@pytest.mark.parametrize("order", [("en", "pl-orig"), ("pl-orig", "en")])
def test_auto_downloads_only_original_caption_and_reads_exact_file(tmp_path, monkeypatch, order):
    from pathlib import Path

    scraper = YouTubeScraper(output_dir=str(tmp_path), whisper_backend="none")
    monkeypatch.setattr(scraper, "get_metadata", lambda url: {
        "automatic_captions": {code: [{}] for code in order}
    })
    requested = []

    def download(cmd, **kwargs):
        requested.append(cmd[cmd.index("--sub-langs") + 1])
        base = cmd[cmd.index("-o") + 1]
        for code in order:
            Path(f"{base}.{code}.vtt").write_text(f"WEBVTT\n\n{code}\n")
        return MagicMock(returncode=0)

    monkeypatch.setattr("scraperx.youtube_scraper.subprocess.run", download)
    result = scraper.get_transcript("https://youtu.be/dQw4w9WgXcQ")
    assert requested == ["pl-orig"]
    assert result.transcript == "pl-orig"


@pytest.mark.parametrize(("language", "metadata", "expected"), [
    ("auto", {"language": "pl", "automatic_captions": {"en": [], "pl": []}}, "pl"),
    ("auto", {"language": "pt-BR", "automatic_captions": {"pt-orig": [], "en": []}}, "pt-orig"),
    ("auto", {"automatic_captions": {"en": [], "de": []}}, None),
    ("auto", {"automatic_captions": {"pl-orig": [], "es-orig": []}}, None),
    ("auto", {"language": "fr", "automatic_captions": {"en": []}}, None),
    ("auto", {"automatic_captions": {"live_chat": []}}, None),
    ("auto", {"automatic_captions": {"all-orig": []}}, None),
    ("auto", {}, None),
    ("en", {"language": "pl", "automatic_captions": {"pl-orig": [], "en": []}}, "en"),
    ("pl", {"automatic_captions": {"en": []}}, None),
])
def test_requested_caption_language(language, metadata, expected):
    from scraperx.youtube_scraper import _caption_language

    assert _caption_language(metadata, language) == expected


def test_ambiguous_captions_use_audio_detection(tmp_path, monkeypatch):
    scraper = YouTubeScraper(output_dir=str(tmp_path), whisper_backend="whisper-cli")
    monkeypatch.setattr(scraper, "get_metadata", lambda url: {"automatic_captions": {"en": [], "fr": []}})
    monkeypatch.setattr(scraper, "_download_audio", lambda *args: str(tmp_path / "clip.mp3"))

    def whisper(cmd, **kwargs):
        from pathlib import Path
        assert cmd[0] == "whisper" and "--language" not in cmd
        directory = Path(cmd[cmd.index("--output_dir") + 1])
        (directory / "clip.txt").write_text("audio")
        return MagicMock(returncode=0)

    monkeypatch.setattr("scraperx.youtube_scraper.subprocess.run", whisper)
    result = scraper.get_transcript("https://youtu.be/dQw4w9WgXcQ")
    assert result.transcript_method == "whisper"
    assert result.transcript == "audio"


@pytest.mark.parametrize("language", ["all", "en,pl", "en.*", "../en", "en/orig", ""])
def test_rejects_caption_patterns_and_paths(tmp_path, language):
    with pytest.raises(ValueError, match="language"):
        YouTubeScraper(output_dir=str(tmp_path), language=language, whisper_backend="none")


@pytest.mark.parametrize(("flag", "expected"), [([], "auto"), (["--language", "pl"], "pl")])
def test_language_cli_forwarding(monkeypatch, flag, expected):
    from scraperx import __main__ as cli

    monkeypatch.setattr("sys.argv", ["scraperx", "https://youtu.be/dQw4w9WgXcQ", *flag])
    with patch.object(cli, "YouTubeScraper") as yt:
        yt.return_value.get_transcript.return_value = YouTubeResult("id", "Title", "Channel")
        cli._main_url()
        assert yt.call_args.kwargs["language"] == expected


def test_original_marker_precedes_translated_track_for_auto():
    from scraperx.youtube_scraper import _caption_language

    meta = {"language": "en", "automatic_captions": {"en": [], "pl-orig": []}}
    assert _caption_language(meta, "auto") == "pl-orig"
    assert _caption_language(meta, "en") == "en"


@pytest.mark.parametrize("language, expected", [("auto", None), ("pl", "pl"), ("pt-BR", "pt")])
def test_language_passed_to_both_whisper_backends(tmp_path, monkeypatch, language, expected):
    import sys
    from pathlib import Path

    scraper = YouTubeScraper(output_dir=str(tmp_path), language=language, whisper_backend="none")
    model = MagicMock()
    model.transcribe.return_value = ([], MagicMock(duration=0))
    monkeypatch.setitem(sys.modules, "faster_whisper", MagicMock(WhisperModel=MagicMock(return_value=model)))
    scraper._transcribe_faster_whisper("clip.mp3")
    assert model.transcribe.call_args.kwargs["language"] == expected

    def whisper(cmd, **kwargs):
        if expected:
            assert cmd[cmd.index("--language") + 1] == expected
        else:
            assert "--language" not in cmd
        Path(cmd[cmd.index("--output_dir") + 1], "clip.txt").write_text("ok")
        return MagicMock(returncode=0)

    monkeypatch.setattr("scraperx.youtube_scraper.subprocess.run", whisper)
    assert scraper._transcribe_whisper_cli("clip.mp3") == "ok"
