# Notification → Webhook (MacroDroid)

Forward Android notifications to a webhook when a chosen **app** and a content
**rule** (keyword / regex) both match — without building or side-loading a
custom APK.

## Why MacroDroid instead of a custom app

The request ("notification access → match app + rule → call a webhook") is
exactly what MacroDroid already does with two building blocks:

- **Notification trigger** — fires on incoming notifications, with built-in
  filters for the source app(s) and the notification title/text
  (contains / exact / regex, case-insensitive).
- **HTTP Request action** — POST/GET/PUT to any URL with a JSON body, custom
  headers, content-type and basic-auth.

Open-source native APKs that do a similar thing (all reviewed):
[NotificationWebhookApp](https://github.com/BigShoots/NotificationWebhookApp),
[NotificationForwarder](https://github.com/ItsAzni/NotificationForwarder),
[message-mirror](https://github.com/Dragon-Born/message-mirror),
[notifications-forwarder](https://github.com/mcosti/notifications-forwarder).
They forward per-app but none do per-rule **content matching → per-rule
webhook routing**, and each needs manual build + signing + side-load. MacroDroid
covers the rule engine natively, so we generate an importable macro instead.

## Files

| File | What it is |
|---|---|
| `Notification_to_Webhook.macro` | Ready-to-import macro. Any app + (blank) keyword → POST JSON to a placeholder URL. Edit after import. |
| `generate_macro.py` | Generates `.macro` files from a rules JSON. Version-control your rules, regenerate on change. |
| `rules.example.json` | Example rule set (bank alert, WhatsApp-from-boss → Slack, OTP regex). |
| `samples/` | The `.macro` files produced from `rules.example.json`. |

## Import

1. Copy the `.macro` file to the phone.
2. Install MacroDroid, grant it **Notification Access**.
3. Tap the file → **Open with MacroDroid** → save. (Single-macro import does not
   touch existing macros.)

## Generate your own

```bash
python3 generate_macro.py --rules my_rules.json --outdir out
```

Each rule object supports:

| Key | Meaning |
|---|---|
| `name` *(req)* | Macro name / filename. |
| `webhook_url` *(req)* | Target URL. |
| `app_package`, `app_name` | App to watch. Omit or `"any"` for all apps. |
| `keyword` | Text to match in title+message. Omit for any content. |
| `regex`, `exact_match`, `ignore_case`, `exclude_text` | Match modifiers. |
| `match_title`, `match_message` | Which part(s) to test (default both). |
| `method` | `POST` (default), `GET`, `PUT`, `DELETE`, `HEAD`. |
| `content_type` | Default `application/json`. |
| `json_template` | Custom body. `{{rule_name}}` + magic-text tokens below. |
| `headers`, `query_params` | `{ "Name": "value" }` maps. |
| `basic_auth` | `{ "username": "...", "password": "..." }`. |

## Notification magic-text tokens

Use these inside `webhook_url`, `json_template` or header values; MacroDroid
fills them in live when the macro fires:

| Token | Value |
|---|---|
| `{not_title}` | Notification title |
| `{notification}` | Notification body / message |
| `{not_app_name}` | App that posted it |
| `{not_app_package}` | Its package name |
| `{not_text_big}` | Expanded text, when present |
| `{not_channel}` | Channel id (Android 8+) |

## Notes

- The `.macro` JSON schema was verified field-by-field against a real published
  export ([BespredeL/MacroDroid](https://github.com/BespredeL/MacroDroid), MIT),
  so output imports on current MacroDroid 5.x.
- If a future MacroDroid version changes the format and an import fails, the
  file still doubles as an exact spec of what to enter in the UI (trigger app +
  keyword, HTTP Request URL + JSON body).
