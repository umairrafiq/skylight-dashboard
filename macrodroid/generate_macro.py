#!/usr/bin/env python3
"""
generate_macro.py — Generate importable MacroDroid ".macro" files that forward
notifications to a webhook when a chosen app AND a content rule both match.

Why this exists
---------------
MacroDroid (Android automation app, free with paid Pro) already ships the two
pieces this task needs:

  * a Notification trigger  — fires on any incoming notification, with built-in
                              filters for the source app(s) and the notification
                              title / text, plus contains / exact / regex modes.
  * an HTTP Request action  — POST/GET/PUT to any URL with a JSON body, headers,
                              content-type, basic-auth, etc.

So instead of writing, signing and side-loading a bespoke APK, we describe the
automation as data and hand MacroDroid an importable macro. A ".macro" file is
just JSON. This script emits that JSON so rules can be version-controlled and
regenerated instead of clicked together by hand.

The JSON field names below were reverse-engineered from a real, published,
working export (BespredeL/MacroDroid, MIT) and verified field-by-field, so the
output imports cleanly on current MacroDroid 5.x.

Usage
-----
  # Generate from the built-in example rules:
  python3 generate_macro.py

  # Generate from your own rules file (see rules.example.json):
  python3 generate_macro.py --rules my_rules.json --outdir out

Each rule becomes one <Name>.macro file you copy to the phone and open with
MacroDroid ("Open with MacroDroid" -> the macro appears in the add-macro
screen). Importing a single .macro never wipes existing macros.
"""

import argparse
import json
import os
import random
import sys

# Magic-text tokens the Notification trigger exposes. Use these inside url,
# json_template or header values and MacroDroid substitutes the live value when
# the macro fires.
MAGIC_TEXT = {
    "title":       "{not_title}",        # notification title
    "text":        "{notification}",     # notification body / message
    "app_name":    "{not_app_name}",     # app that posted it
    "app_package": "{not_app_package}",  # its package name
    "big_text":    "{not_text_big}",     # expanded text, when present
    "channel":     "{not_channel}",      # channel id (Android 8+)
}

# Default JSON body sent to the webhook. Override per-rule with "json_template".
DEFAULT_JSON_TEMPLATE = (
    "{\n"
    '  "rule": "{{rule_name}}",\n'
    '  "app": "' + MAGIC_TEXT["app_name"] + '",\n'
    '  "package": "' + MAGIC_TEXT["app_package"] + '",\n'
    '  "title": "' + MAGIC_TEXT["title"] + '",\n'
    '  "text": "' + MAGIC_TEXT["text"] + '"\n'
    "}"
)


def _siguid():
    """A signed 64-bit id, matching MacroDroid's m_SIGUID / m_GUID format."""
    return random.randint(-(2 ** 63), 2 ** 63 - 1)


def build_notification_trigger(rule):
    """Notification trigger: matches source app(s) AND (optionally) content.

    rule keys used:
      app_package / app_name : the app to watch. Omit (or "any") for all apps.
      keyword                : text to look for in title+message. Omit for any.
      regex (bool)           : treat keyword as a regular expression.
      exact_match (bool)     : whole-string match instead of "contains".
      ignore_case (bool)     : case-insensitive (default True).
      exclude_text (bool)    : fire when the keyword is NOT present.
      match_title / match_message (bool): which part(s) to test (default both).
    """
    pkg = rule.get("app_package")
    name = rule.get("app_name")
    any_app = not pkg or str(pkg).lower() == "any"

    keyword = rule.get("keyword", "") or ""

    # matchOption* : 0 = do match this field, 2 = ignore this field.
    match_title = rule.get("match_title", True)
    match_message = rule.get("match_message", True)

    return {
        "enableRegex": bool(rule.get("regex", False)),
        "ignoreCase": bool(rule.get("ignore_case", True)),
        "m_applicationNameList": ["Any Application"] if any_app else [name or pkg],
        "m_exactMatch": bool(rule.get("exact_match", False)),
        "m_excludeApps": False,
        "m_excludes": bool(rule.get("exclude_text", False)),
        "m_ignoreOngoing": True,
        "m_option": 0,
        "m_packageNameList": ["Any Application"] if any_app else [pkg],
        "m_soundOption": 0,
        "m_supressMultiples": bool(rule.get("suppress_multiples", True)),
        "m_textContent": keyword,
        "matchOptionMessage": 0 if match_message else 2,
        "matchOptionTitle": 0 if match_title else 2,
        "separateTitleAndMessage": False,
        "disableLogging": False,
        "m_SIGUID": _siguid(),
        "m_classType": "NotificationTrigger",
        "m_constraintList": [],
        "m_isDisabled": False,
        "m_isOrCondition": False,
    }


def build_http_action(rule):
    """HTTP Request action: POST (default) the JSON body to the webhook URL."""
    method = str(rule.get("method", "POST")).upper()
    # MacroDroid requestType enum: 0=GET, 1=POST, 2=PUT, 3=DELETE, 4=HEAD.
    request_type = {"GET": 0, "POST": 1, "PUT": 2, "DELETE": 3, "HEAD": 4}.get(method, 1)

    body = rule.get("json_template", DEFAULT_JSON_TEMPLATE)
    body = body.replace("{{rule_name}}", rule.get("name", "notification"))

    # Optional custom headers: {"Authorization": "Bearer ..."} -> MacroDroid list.
    header_params = [
        {"paramName": k, "paramValue": v} for k, v in rule.get("headers", {}).items()
    ]
    # Optional query-string params: {"token": "abc"} -> MacroDroid list.
    query_params = [
        {"paramName": k, "paramValue": v} for k, v in rule.get("query_params", {}).items()
    ]

    send_body = request_type in (1, 2, 3)  # methods that carry a body

    return {
        "requestConfig": {
            "allowAnyCertificate": True,
            "basicAuthEnabled": bool(rule.get("basic_auth")),
            "basicAuthPassword": (rule.get("basic_auth") or {}).get("password", ""),
            "basicAuthUsername": (rule.get("basic_auth") or {}).get("username", ""),
            "blockNextAction": True,
            "clientCertEnabled": False,
            "clientCertKeyStoreDisplayName": "",
            "clientCertKeyStoreUri": "",
            "clientCertPassword": "",
            "contentBodyDynamicFileName": "",
            "contentBodyFileDisplayName": "",
            "contentBodyFileUri": "",
            "contentBodyFolderDisplayName": "",
            "contentBodyFolderUri": "",
            "contentBodySource": 0,
            "contentBodyText": body if send_body else "",
            "contentType": rule.get("content_type", "application/json") if send_body else "",
            "followRedirects": False,
            "headerParams": header_params,
            "localFileUri": "",
            "prettifyJson": False,
            "queryParams": query_params,
            "requestTimeOutSeconds": 30,
            "requestType": request_type,
            "responseVariableName": "responseBody",
            "saveResponseFileName": "",
            "saveResponseFolderPathDisplayName": "",
            "saveResponseFolderPathUri": "",
            "saveResponseType": 1,
            "saveReturnCodeToVariable": False,
            "saveReturnHeadersToVariable": False,
            "urlToOpen": rule["webhook_url"],
            "useLocalFileUri": False,
            "useStaticContentBodyFile": False,
        },
        "disableLogging": False,
        "m_SIGUID": _siguid(),
        "m_classType": "HttpRequestAction",
        "m_constraintList": [],
        "m_isDisabled": False,
        "m_isOrCondition": False,
    }


def build_macro(rule):
    """Wrap one trigger + one action into a complete importable macro object."""
    return {
        "globalVariables": [],
        "macro": {
            "disabledTimestamp": 0,
            "exportedActionBlocks": [],
            "forceEvenIfNotEnabledTimestamp": 0,
            "isActionBlock": False,
            "isExtra": False,
            "isFavourite": False,
            "lastEditedTimestamp": 0,
            "localVariables": [],
            "localVarsAlphabetical": False,
            "m_GUID": _siguid(),
            "m_actionList": [build_http_action(rule)],
            "m_category": rule.get("category", "Notification Webhooks"),
            "m_constraintList": [],
            "m_description": rule.get("description", ""),
            "m_descriptionOpen": False,
            "m_enabled": True,
            "m_excludeLog": False,
            "m_headingColor": 0,
            "m_isOrCondition": False,
            "m_name": rule["name"],
            "m_triggerList": [build_notification_trigger(rule)],
        },
        "macroExportVersion": 1,
    }


# Rules used when no --rules file is supplied. Edit freely.
EXAMPLE_RULES = [
    {
        "name": "Bank alert -> webhook",
        "description": "POST bank notifications containing 'debited' to my server.",
        "app_package": "com.example.bank",
        "app_name": "My Bank",
        "keyword": "debited",
        "ignore_case": True,
        "webhook_url": "https://example.com/hooks/bank",
        "method": "POST",
    },
    {
        "name": "WhatsApp from boss -> Slack",
        "description": "Forward WhatsApp messages whose title contains 'Boss'.",
        "app_package": "com.whatsapp",
        "app_name": "WhatsApp",
        "keyword": "Boss",
        "match_message": False,          # only test the title (contact name)
        "webhook_url": "https://hooks.slack.com/services/XXX/YYY/ZZZ",
        "method": "POST",
        "json_template": '{ "text": "WhatsApp from {not_title}: {notification}" }',
    },
]


def slugify(name):
    keep = [c if c.isalnum() else "_" for c in name]
    return "".join(keep).strip("_") or "macro"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rules", help="JSON file: a list of rule objects.")
    ap.add_argument("--outdir", default=".", help="Where to write .macro files.")
    ap.add_argument("--seed", type=int, help="Seed the id generator (reproducible output).")
    args = ap.parse_args(argv)

    if args.seed is not None:
        random.seed(args.seed)

    if args.rules:
        with open(args.rules, "r", encoding="utf-8") as fh:
            rules = json.load(fh)
    else:
        rules = EXAMPLE_RULES

    if not isinstance(rules, list) or not rules:
        sys.exit("Rules must be a non-empty JSON list of rule objects.")

    os.makedirs(args.outdir, exist_ok=True)
    for rule in rules:
        if "name" not in rule or "webhook_url" not in rule:
            sys.exit(f"Each rule needs 'name' and 'webhook_url'. Bad rule: {rule!r}")
        macro = build_macro(rule)
        path = os.path.join(args.outdir, slugify(rule["name"]) + ".macro")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(macro, fh, ensure_ascii=False, indent=1)
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
