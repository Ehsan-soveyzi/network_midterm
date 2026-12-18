from __future__ import annotations

import csv
import subprocess
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle


ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "assets"
OUT.mkdir(parents=True, exist_ok=True)

BLUE = "#1F4E79"
BLUE2 = "#5B9BD5"
TEAL = "#2A7F72"
ORANGE = "#D97706"
RED = "#C43C39"
GRAY = "#687382"
LIGHT = "#EAF2F8"
LIGHT2 = "#F4F7FA"


def finish(fig, name):
    fig.savefig(OUT / name, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def box(ax, x, y, w, h, title, subtitle="", color=BLUE):
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.025,rounding_size=0.04",
        linewidth=2, edgecolor=color, facecolor=LIGHT2,
    )
    ax.add_patch(patch)
    ax.text(x + w / 2, y + h * 0.62, title, ha="center", va="center",
            fontsize=14, fontweight="bold", color=color)
    if subtitle:
        ax.text(x + w / 2, y + h * 0.3, subtitle, ha="center", va="center",
                fontsize=9.5, color=GRAY)


def arrow(ax, start, end, label="", color=GRAY, curve=0.0):
    a = FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=16,
                        linewidth=1.8, color=color,
                        connectionstyle=f"arc3,rad={curve}")
    ax.add_patch(a)
    if label:
        mx = (start[0] + end[0]) / 2
        my = (start[1] + end[1]) / 2 + (0.08 if curve >= 0 else -0.08)
        ax.text(mx, my, label, ha="center", va="center", fontsize=9,
                color=color, bbox=dict(facecolor="white", edgecolor="none", pad=1))


def architecture():
    fig, ax = plt.subplots(figsize=(12, 6))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 6)
    ax.axis("off")
    box(ax, 0.4, 2.0, 2.6, 2.0, "CLIENT", "CLI + ServerInbox", BLUE)
    box(ax, 9.0, 2.0, 2.6, 2.0, "SERVER", "Receive + Reassemble", TEAL)
    box(ax, 4.1, 3.35, 3.8, 1.25, "RUDP PROTOCOL", "Packet encode/decode + checksum", BLUE2)
    box(ax, 4.1, 1.25, 3.8, 1.25, "NETWORK EMULATOR", "loss / delay / corrupt / duplicate", ORANGE)
    arrow(ax, (3.0, 3.0), (4.1, 3.9), "OPEN / DATA / CLOSE", BLUE)
    arrow(ax, (7.9, 3.9), (9.0, 3.0), "UDP datagrams", BLUE)
    arrow(ax, (9.0, 2.55), (7.9, 1.9), "ACK / RESPONSE", TEAL)
    arrow(ax, (4.1, 1.9), (3.0, 2.55), "retry path", ORANGE)
    ax.text(6, 5.35, "Project architecture and data path", ha="center",
            fontsize=19, fontweight="bold", color="#18334F")
    ax.text(6, 0.55, "event_log.py records TX, RX, timeout and emulator events on both sides",
            ha="center", fontsize=10.5, color=GRAY)
    finish(fig, "architecture.png")


def packet_header():
    fig, ax = plt.subplots(figsize=(12, 3.4))
    ax.set_xlim(0, 20)
    ax.set_ylim(0, 4)
    ax.axis("off")
    fields = [
        ("TYPE", 2, BLUE), ("SEQUENCE", 4, BLUE2), ("ACK", 4, TEAL),
        ("PAYLOAD\nLEN", 2, ORANGE), ("CHECKSUM", 2, RED), ("PAYLOAD", 6, GRAY),
    ]
    x = 0
    for label, width, color in fields:
        ax.add_patch(Rectangle((x, 1.25), width, 1.25, facecolor=color,
                               edgecolor="white", linewidth=2))
        label_size = 8.0 if width == 2 and len(label) > 5 else 10.5
        ax.text(x + width / 2, 1.88, label, ha="center", va="center",
                color="white", fontsize=label_size, fontweight="bold")
        ax.text(x + width / 2, 1.0, "variable" if label == "PAYLOAD" else f"{width} bytes",
                ha="center", va="top", fontsize=9, color=GRAY)
        x += width
    ax.text(10, 3.25, "RUDP packet layout", ha="center", fontsize=18,
            fontweight="bold", color="#18334F")
    ax.text(7, 0.25, "Fixed header: 14 bytes", ha="center", fontsize=10.5,
            color=BLUE, fontweight="bold")
    finish(fig, "packet-header.png")


def state_node(ax, x, y, text, color=BLUE, w=2.4, h=0.8):
    p = FancyBboxPatch((x - w / 2, y - h / 2), w, h,
                       boxstyle="round,pad=0.03,rounding_size=0.12",
                       facecolor=LIGHT2, edgecolor=color, linewidth=2)
    ax.add_patch(p)
    ax.text(x, y, text, ha="center", va="center", fontsize=10.5,
            fontweight="bold", color=color)


def sender_fsm():
    fig, ax = plt.subplots(figsize=(10, 6.4))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 7)
    ax.axis("off")
    state_node(ax, 2, 5.5, "CLOSED", GRAY)
    state_node(ax, 5, 5.5, "WAIT OPEN ACK", BLUE)
    state_node(ax, 8, 5.5, "READY", TEAL)
    state_node(ax, 8, 3.1, "WAIT START ACK", BLUE)
    state_node(ax, 5, 3.1, "WAIT DATA ACK", ORANGE)
    state_node(ax, 2, 3.1, "WAIT RESPONSE", TEAL)
    state_node(ax, 5, 1.0, "WAIT CLOSE ACK", GRAY)
    arrow(ax, (3.2, 5.5), (3.8, 5.5), "send OPEN")
    arrow(ax, (6.2, 5.5), (6.8, 5.5), "ACK")
    arrow(ax, (8, 5.1), (8, 3.55), "text / file")
    arrow(ax, (6.8, 3.1), (6.2, 3.1), "ACK")
    arrow(ax, (3.8, 3.1), (3.2, 3.1), "last DATA ACK")
    arrow(ax, (2, 3.55), (7.2, 5.15), "RESPONSE + send ACK", TEAL, curve=0.2)
    arrow(ax, (7.2, 5.15), (5.5, 1.4), "exit / send CLOSE", GRAY, curve=-0.08)
    arrow(ax, (4.2, 1.4), (2, 5.05), "ACK", GRAY, curve=-0.16)
    ax.text(5, 6.55, "Sender finite-state view", ha="center", fontsize=18,
            fontweight="bold", color="#18334F")
    ax.text(5, 0.25, "Timeout in an ACK-waiting state means resend the same sequence number",
            ha="center", fontsize=9.5, color=GRAY)
    finish(fig, "sender-fsm.png")


def receiver_fsm():
    fig, ax = plt.subplots(figsize=(10, 6.2))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 7)
    ax.axis("off")
    state_node(ax, 2, 5.5, "NO SESSION", GRAY)
    state_node(ax, 5, 5.5, "CONNECTED", TEAL)
    state_node(ax, 8, 5.5, "MESSAGE META", BLUE)
    state_node(ax, 8, 3.0, "RECEIVING DATA", ORANGE)
    state_node(ax, 5, 3.0, "WAIT RESPONSE ACK", BLUE)
    state_node(ax, 2, 3.0, "CLOSED", GRAY)
    arrow(ax, (3.2, 5.5), (3.8, 5.5), "OPEN / ACK")
    arrow(ax, (6.2, 5.5), (6.8, 5.5), "MESSAGE_START")
    arrow(ax, (8, 5.1), (8, 3.45), "valid metadata")
    arrow(ax, (6.8, 3.0), (6.2, 3.0), "complete message")
    arrow(ax, (5, 3.45), (5, 5.05), "RESPONSE ACK")
    arrow(ax, (3.8, 5.15), (2.6, 3.45), "CLOSE / ACK", GRAY, curve=0.1)
    arrow(ax, (7.7, 2.55), (7.7, 2.55), "")
    ax.annotate("next DATA", xy=(8.85, 3.0), xytext=(8.85, 3.9),
                arrowprops=dict(arrowstyle="->", color=ORANGE,
                                connectionstyle="arc3,rad=0.6"),
                ha="center", fontsize=9, color=ORANGE)
    ax.text(5, 6.55, "Receiver finite-state view", ha="center", fontsize=18,
            fontweight="bold", color="#18334F")
    ax.text(5, 0.65, "Duplicate or out-of-order DATA is not appended; the latest valid ACK is sent again",
            ha="center", fontsize=9.5, color=GRAY)
    finish(fig, "receiver-fsm.png")


def retransmission():
    fig, ax = plt.subplots(figsize=(8, 7.5))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    ax.axis("off")
    ax.plot([2, 2], [1, 9], color=GRAY, linewidth=1.5)
    ax.plot([8, 8], [1, 9], color=GRAY, linewidth=1.5)
    ax.text(2, 9.45, "CLIENT", ha="center", fontsize=13, fontweight="bold", color=BLUE)
    ax.text(8, 9.45, "SERVER", ha="center", fontsize=13, fontweight="bold", color=TEAL)
    events = [
        (8.3, "DATA seq=3 (dropped)", BLUE, True),
        (6.9, "Timeout = 500 ms", RED, None),
        (5.5, "DATA seq=3 (retry)", BLUE, True),
        (4.1, "ACK=3", TEAL, False),
        (2.7, "next packet", BLUE, True),
    ]
    for y, label, color, forward in events:
        if forward is None:
            ax.text(2.35, y, label, ha="left", va="center", fontsize=10.5,
                    color=color, fontweight="bold")
            ax.plot([1.7, 2.3], [y - 0.18, y + 0.18], color=RED, linewidth=2)
            continue
        start, end = ((2, y), (8, y - 0.45)) if forward else ((8, y), (2, y - 0.45))
        arrow(ax, start, end, label, color)
        if "dropped" in label:
            ax.text(5.1, y - 0.25, "X", fontsize=20, color=RED, fontweight="bold")
    ax.text(5, 0.8, "The sequence number stays unchanged until its ACK arrives",
            ha="center", fontsize=10, color=GRAY)
    ax.text(5, 9.9, "Timeout and retransmission", ha="center", fontsize=18,
            fontweight="bold", color="#18334F")
    finish(fig, "retransmission.png")


def error_flow():
    fig, ax = plt.subplots(figsize=(8, 7.3))
    ax.set_xlim(0, 8)
    ax.set_ylim(0, 9)
    ax.axis("off")
    state_node(ax, 4, 8.0, "UDP packet received", BLUE, 3.2)
    state_node(ax, 4, 6.4, "Checksum and length valid?", ORANGE, 3.6)
    state_node(ax, 1.8, 4.6, "Reject packet", RED, 2.4)
    state_node(ax, 5.9, 4.6, "Expected sequence?", TEAL, 3.0)
    state_node(ax, 2.8, 2.6, "Accept + deliver once", TEAL, 3.0)
    state_node(ax, 6.2, 2.6, "Duplicate / out-of-order", ORANGE, 3.0)
    state_node(ax, 4.5, 0.9, "Send latest valid ACK", BLUE, 3.0)
    arrow(ax, (4, 7.6), (4, 6.85))
    arrow(ax, (3.0, 6.0), (2.1, 5.0), "No", RED)
    arrow(ax, (5.0, 6.0), (5.7, 5.0), "Yes", TEAL)
    arrow(ax, (5.5, 4.2), (3.3, 3.05), "Yes", TEAL)
    arrow(ax, (6.4, 4.2), (6.2, 3.05), "No", ORANGE)
    arrow(ax, (3.0, 2.2), (4.1, 1.3))
    arrow(ax, (6.0, 2.2), (4.9, 1.3))
    ax.text(4, 8.75, "Receive-side validation path", ha="center", fontsize=18,
            fontweight="bold", color="#18334F")
    finish(fig, "error-flow.png")


def scenario_chart():
    path = ROOT / "results" / "verification-20261218" / "scenarios" / "summary.csv"
    rows = list(csv.DictReader(path.open(encoding="utf-8-sig")))
    text_rows = [r for r in rows if r["kind"] == "text"]
    nums = [int(r["scenario"]) for r in text_rows]
    retries = [int(r["retransmissions"]) for r in text_rows]
    duplicates = [int(r["duplicates"]) for r in text_rows]
    colors = [RED if r["outcome"] != "verified" else BLUE for r in text_rows]
    fig, ax = plt.subplots(figsize=(11, 5.8))
    x = list(range(len(nums)))
    ax.bar([i - 0.18 for i in x], retries, width=0.36, label="Retransmissions", color=colors)
    ax.bar([i + 0.18 for i in x], duplicates, width=0.36, label="Duplicates", color=ORANGE)
    ax.set_xticks(x, [str(n) for n in nums])
    ax.set_xlabel("Scenario")
    ax.set_ylabel("Observed packets")
    ax.set_title("Scenario verification results (text run)", loc="left", fontsize=16,
                 fontweight="bold", color="#18334F")
    ax.grid(axis="y", alpha=0.22)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, ncol=2)
    ax.annotate("Permanent outage\ncontrolled failure", xy=(12, retries[12]),
                xytext=(10.0, 7.2), arrowprops=dict(arrowstyle="->", color=RED),
                color=RED, fontsize=9, ha="center")
    finish(fig, "scenario-results.png")


def performance_chart():
    path = ROOT / "results" / "verification-20261218" / "performance" / "averages.csv"
    rows = list(csv.DictReader(path.open(encoding="utf-8-sig")))
    loss = [float(r["loss_percent"]) for r in rows]
    duration = [float(r["elapsed_ms"]) / 1000 for r in rows]
    retries = [float(r["retransmissions"]) for r in rows]
    throughput = [float(r["throughput_KiB_per_sec"]) for r in rows]
    fig, axes = plt.subplots(3, 1, figsize=(9, 10.5), constrained_layout=True)
    plots = [
        (axes[0], duration, BLUE, "Transfer duration", "seconds"),
        (axes[1], retries, ORANGE, "DATA retransmissions", "packets"),
        (axes[2], throughput, TEAL, "Useful throughput (log scale)", "KiB/s"),
    ]
    for ax, values, color, title, ylabel in plots:
        ax.plot(loss, values, marker="o", linewidth=2.6, markersize=7, color=color)
        for x, y in zip(loss, values):
            label = f"{y:.1f}" if y < 1000 else f"{y:,.0f}"
            ax.annotate(label, (x, y), xytext=(0, 7), textcoords="offset points",
                        ha="center", fontsize=8.5, color=color)
        ax.set_title(title, loc="left", fontweight="bold", color="#18334F")
        ax.set_ylabel(ylabel)
        ax.grid(alpha=0.22)
        ax.spines[["top", "right"]].set_visible(False)
    axes[2].set_yscale("log")
    axes[2].set_xlabel("Configured loss per direction (%)")
    fig.suptitle("Stop-and-Wait performance on a 1 MiB transfer", fontsize=18,
                 fontweight="bold", color="#18334F")
    finish(fig, "performance.png")


def wireshark_flow():
    tshark = Path(r"C:\Program Files\Wireshark\tshark.exe")
    pcap = ROOT / "wireshark_results" / "rudp_test.pcapng"
    cmd = [
        str(tshark), "-r", str(pcap), "-Y", "udp", "-T", "fields",
        "-E", "separator=|", "-e", "frame.number", "-e", "frame.time_relative",
        "-e", "udp.srcport", "-e", "udp.dstport", "-e", "udp.payload",
    ]
    output = subprocess.run(cmd, check=True, capture_output=True, text=True).stdout
    records = []
    names = {1: "DATA", 2: "ACK", 3: "OPEN", 4: "CLOSE", 5: "MESSAGE_START", 6: "RESPONSE"}
    for line in output.splitlines():
        frame, t, src, dst, payload = line.split("|")
        ptype = int(payload[:4], 16)
        seq = int(payload[4:12], 16)
        ack = int(payload[12:20], 16)
        records.append((int(frame), float(t), int(src), int(dst), names[ptype], seq, ack))
    fig, ax = plt.subplots(figsize=(9, 9))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    ax.axis("off")
    ax.plot([2, 2], [0.8, 9.1], color=GRAY, linewidth=1.5)
    ax.plot([8, 8], [0.8, 9.1], color=GRAY, linewidth=1.5)
    ax.text(2, 9.45, "CLIENT :60661", ha="center", fontsize=12, fontweight="bold", color=BLUE)
    ax.text(8, 9.45, "SERVER :5000", ha="center", fontsize=12, fontweight="bold", color=TEAL)
    y = 8.7
    for frame, t, src, dst, name, seq, ack in records:
        forward = dst == 5000
        start, end = ((2, y), (8, y - 0.38)) if forward else ((8, y), (2, y - 0.38))
        color = BLUE if forward else TEAL
        detail = f"#{frame}  {name}  seq={seq}  ack={ack}"
        arrow(ax, start, end, detail, color)
        ax.text(5, y - 0.62, f"t={t:.6f}s", ha="center", fontsize=7.8, color=GRAY)
        y -= 1.0
    ax.text(5, 9.9, "Actual UDP exchange captured in Wireshark", ha="center",
            fontsize=17, fontweight="bold", color="#18334F")
    finish(fig, "wireshark-flow.png")


if __name__ == "__main__":
    architecture()
    packet_header()
    sender_fsm()
    receiver_fsm()
    retransmission()
    error_flow()
    scenario_chart()
    performance_chart()
    wireshark_flow()
    print(f"Created figures in {OUT}")
