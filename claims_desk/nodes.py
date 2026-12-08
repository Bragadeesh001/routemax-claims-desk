from claims_desk.models import ClaimState


def parse_email(state: ClaimState) -> dict:
    lines = state["raw_text"].splitlines()
    sent_date = ""
    attachments = []
    body_start = len(lines)
    # Headers run until the first blank line; everything after it is the message body.
    for index, line in enumerate(lines):
        if line.strip() == "":
            body_start = index + 1
            break
        name, _, value = line.partition(":")
        value = value.strip()
        if name == "Date":
            sent_date = value.split(" ")[0]
        elif name == "Attachments" and value.lower() != "none":
            for attachment in value.split(","):
                attachments.append(attachment.strip())
    body = "\n".join(lines[body_start:]).strip()
    return {"sent_date": sent_date, "attachments": attachments, "body": body}
