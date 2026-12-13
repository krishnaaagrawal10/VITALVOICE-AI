from pathlib import Path
from typing import Any, Dict, List


def _escape_pdf_text(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def generate_pdf_report(output_path: str, report_title: str, summary: Dict[str, Any]) -> str:
    """
    Generates a clean, valid PDF 1.4 health-monitoring summary report.
    Uses reportlab if installed, otherwise falls back to a deterministic built-in PDF writer.
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    lines: List[str] = [
        "VITALVOICE AI - Voice Monitoring Report",
        f"Title: {report_title}",
        f"Analysis ID: {summary.get('analysis_id', 'N/A')}",
        f"Triage Status: {str(summary.get('triage_level', 'green')).upper()}",
        f"Date: {summary.get('created_at', 'N/A')}",
        "",
        "Summary:",
        str(summary.get("summary_text", "No summary available."))[:100],
        "",
        "Key Acoustic Measurements:",
    ]

    features = summary.get("features", {})
    for k in ("pitch_mean", "jitter", "shimmer", "hnr", "rms_energy", "pause_ratio"):
        if k in features:
            lines.append(f"  - {k}: {features[k]}")

    deviating = summary.get("deviating_features", [])
    lines.append("")
    lines.append(f"Baseline Deviations: {', '.join(deviating) if deviating else 'None detected'}")
    lines.append(f"Recommendation: {str(summary.get('recommendation', 'Continue routine monitoring.'))[:95]}")
    lines.append("")
    lines.append("Disclaimer: Screening & monitoring aid only. Not a clinical diagnosis.")

    # Minimal valid PDF 1.4 document with Helvetica text stream
    stream_lines = ["BT", "/F1 11 Tf", "50 760 Td", "15 TL"]
    for idx, line in enumerate(lines):
        safe = _escape_pdf_text(line.encode("latin-1", "replace").decode("latin-1"))
        if idx == 0:
            stream_lines.append(f"({safe}) Tj")
        else:
            stream_lines.append(f"T* ({safe}) Tj")
    stream_lines.append("ET")
    stream_bytes = "\n".join(stream_lines).encode("latin-1")

    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream_bytes)} >> stream\n".encode("latin-1") + stream_bytes + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)

    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode("latin-1"))
    pdf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        pdf.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    pdf.extend(
        f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    )

    path.write_bytes(bytes(pdf))
    return str(path)
