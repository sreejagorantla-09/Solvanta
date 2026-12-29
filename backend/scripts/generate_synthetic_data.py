"""Rebuild the fictional Phase 4 corpus. No API calls or customer data."""
import csv
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEST = Path(__file__).resolve().parents[2] / "data" / "synthetic"
# Each recipe binds a symptom to the diagnostic clue, explanation and action.
RECIPES = {
    "Authentication": (35, [
        ("AUTH_401", "Sign-in loops", "the login screen keeps coming back", "Cookies blocked", "the browser blocked the session cookie", "allow cookies for the app site"),
        ("AUTH_401", "Sign-in loops", "I get sent back to login", "Clock offset 14 min", "the device clock is out of sync", "enable automatic date and time"),
        ("OTP_03", "Delayed login codes", "my login codes arrive too late", "Mail grouped in Digest", "the inbox batches messages", "turn off digest delivery for the sign-in sender"),
    ]),
    "Application crash": (35, [
        ("ERR_504", "Crash at startup", "the app closes right after the logo", "Startup module v2.4", "version 2.4 has a startup regression", "install the approved 2.4.1 patch"),
        ("ERR_504", "Crash at startup", "it drops me at the home screen after the logo", "Storage available: 8 MB", "there is too little working space", "use a device with sufficient free space"),
        ("UI_16", "Crash on preview", "opening a preview closes the window", "Preview renderer: legacy", "the legacy preview renderer is incompatible", "select standard preview mode"),
    ]),
    "Network": (30, [
        ("ERR_504", "Sync timeout", "sync hangs on the last item", "Proxy timeout", "the proxy interrupted sync", "retry on an approved direct connection"),
        ("ERR_504", "Sync timeout", "changes never finish syncing", "Offline mode on", "offline mode paused sync", "turn off offline mode and resume sync"),
        ("NET_08", "Intermittent connection", "I keep losing my connection", "Weak signal", "the wireless signal is unstable", "move closer to the access point"),
    ]),
    "Payment": (25, [
        ("ERR_504", "Payment status missing", "checkout timed out after payment", "Receipt pending", "settlement confirmation is delayed", "avoid paying again and have billing verify the receipt"),
        ("PAY_22", "Duplicate charge concern", "the same amount appears twice", "Pending and settled entries", "a temporary authorization is still visible", "ask billing to compare the two entries before taking action"),
    ]),
    "Notifications": (20, [
        ("NTF_01", "Missing alerts", "alerts stopped showing up", "Focus enabled", "focus mode silences alerts", "allow alerts in the focus schedule"),
        ("NTF_01", "Missing alerts", "I never receive reminders", "Channel disabled", "the reminders channel is muted", "enable the reminder channel"),
    ]),
    "Performance": (20, [
        ("SLOW_7", "Dashboard lag", "scrolling the dashboard takes seconds", "All time selected", "the report includes all historical activity", "filter the report to this month"),
        ("SLOW_7", "Dashboard lag", "my overview freezes when scrolling", "Motion effects on", "animation overloads the renderer", "enable reduced motion"),
    ]),
    "Compatibility": (15, [
        ("VER_12", "Unsupported feature", "shared views are missing", "Legacy client", "the old client lacks shared views", "open the supported web client"),
        ("VER_12", "Unsupported feature", "the export option is missing", "Mobile edition", "that export requires the desktop edition", "open the supported desktop edition"),
    ]),
    "Security": (10, [
        ("SEC_09", "Unexpected sign-in", "I received an unfamiliar sign-in alert", "Session unrecognized", "the event needs specialist review", "contact the security team through the verified support portal"),
        ("SEC_12", "Suspicious message", "an email asks for my password", "Sender mismatch", "the sender failed verification", "report the message to security without opening any links"),
    ]),
    "General inquiry": (10, [
        ("", "Export location", "I cannot locate the downloaded report", "Export completed", "exports use the Downloads folder", "open Downloads and sort by date"),
        ("", "Language preference", "the menus appear in another language", "Locale automatic", "the language follows device preferences", "select your preferred language in Display"),
    ]),
}
PRODUCTS = ["TaskFlow", "CloudVault", "PayBridge", "ConnectHub", "ShopSphere"]
CONTACT = ["I am Mira Example, mira@example.com.", "Call +1 202-555-0148.",
           "Account DEMO-ACCT-3812, 14 Fiction Lane, Testville.",
           "Demo payment reference TEST-CARD-0000.",
           "Log: api_key=DEMO_NOT_A_REAL_KEY_0001", "Log: Bearer DEMO_INVALID_TOKEN_001"]


def generate():
    rng = random.Random(410)
    language = random.Random(52)
    outcomes = ["verified"]*160 + ["unresolved"]*20 + ["reopened"]*10 + ["unverified"]*10
    rng.shuffle(outcomes)
    rows = []
    for group, (count, recipes) in RECIPES.items():
        for i in range(count):
            n = len(rows)+1
            outcome = outcomes[n-1]
            code, subject, symptom, clue, cause, action = recipes[i % len(recipes)]
            product = PRODUCTS[n % 5] if group != "Payment" else ["PayBridge", "ShopSphere"][i % 2]
            os = rng.choice(["Android 14", "Windows 11", "iOS 17", "macOS 14"])
            if group == "Compatibility" and i % 2:
                os = "Android 14"
            version = "2.4" if group == "Application crash" else rng.choice(["2.1", "2.4", "3.0"])
            if n == 36:
                product, os = "TaskFlow", "Android 14"
            source = f"HIST-{n:04d}"
            greeting = rng.choice(["Hi, sorry for the long note.", "Good morning.", "Can someone help?", "Hello again."])
            extra = CONTACT[(n//4) % len(CONTACT)] if n % 4 == 0 else ""
            opening = language.choice([
                f"On {product} {version}, {symptom}.",
                f"{symptom.capitalize()}. This started yesterday on {product} {version}.",
                f"Could you help with {product}? Since moving to {version}, {symptom}.",
                f"Reporting this from {product} v{version}: {symptom}.",
            ])
            texts = [
                f"{greeting} {opening} {extra}".strip(),
                language.choice(["What system are you using and what does the status panel show?",
                                 "Could you share the OS and any diagnostic text? Please leave out personal details.",
                                 f"Thanks for contacting {product}. Which OS and status message do you see?"]),
                language.choice([f"{os}. The panel says {clue}. {code}",
                                 f"Device: {os}\nDiagnostics: {clue}\nCode: {code or 'none'}",
                                 f"Using {os} here. I copied this from the status page: {clue} {code}"]).strip(),
                language.choice(["Does the same thing happen after reopening the app?",
                                 "Does refreshing the view make any difference?",
                                 "Can you check the status again in a few minutes?"]),
                rng.choice(["Yes, no change. Thanks for checking.", "I tried twice. Same problem.", "Still happening. Sorry for the late reply."]),
                f"Our checks suggest {cause}. Please {action}.",
            ]
            if outcome == "verified":
                texts.append(language.choice([f"Confirmed: the issue is resolved. I followed your advice to {action}.",
                                              f"That worked. Everything looks normal again on {os}.",
                                              "I checked again this afternoon. Fixed, thanks! Please close this case."]))
            elif outcome == "reopened":
                texts.extend(["It worked this morning.", "Thanks, we will close the case.", "It came back tonight. Please reopen this."])
            elif outcome == "unresolved":
                texts.append("Still blocked after trying that. What else can we do?")
            start = datetime(2025, 1, 1, tzinfo=timezone.utc) + timedelta(hours=n*6)
            messages = [dict(sequence_no=j, speaker="customer" if j%2 else "agent",
                             timestamp=(start+timedelta(minutes=j*7)).isoformat(), body=body)
                        for j, body in enumerate(texts, 1)]
            rows.append(dict(source_ticket_id=source, subject=subject, product=product,
                             product_version=version, operating_system=os, error_codes=[code] if code else [],
                             category="Other" if group=="Compatibility" else group,
                             subtype=group if group=="Compatibility" else "",
                             priority="high" if group in ("Payment","Security") else "medium",
                             status=outcome if outcome in ("unresolved","reopened") else "resolved",
                             is_verified=outcome=="verified", verification_sequence=7 if outcome=="verified" else None,
                             messages=messages))
    return rows


if __name__ == "__main__":
    DEST.mkdir(parents=True, exist_ok=True)
    tickets = generate()
    for name, records in [("historical_tickets", tickets), ("invalid_tickets", [
        {**tickets[0], "product":""}, {**tickets[1], "messages":[]}, {**tickets[2], "status":"unknown"}])]:
        (DEST / f"{name}.json").write_text(json.dumps(records, indent=2)+"\n", encoding="utf8", newline="\n")
    with (DEST/"historical_tickets.csv").open("w", newline="", encoding="utf8") as output:
        columns = [k for k in tickets[0] if k!="messages"] + list(tickets[0]["messages"][0])
        writer = csv.DictWriter(output, fieldnames=columns)
        writer.writeheader()
        for ticket in tickets:
            for message in ticket["messages"]:
                writer.writerow({**{k:v for k,v in ticket.items() if k!="messages"}, **message,
                                 "error_codes":"|".join(ticket["error_codes"]), "is_verified":str(ticket["is_verified"]).lower()})
    print(len(tickets), "tickets,", sum(len(t["messages"]) for t in tickets), "messages")
