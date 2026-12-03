import os

import requests


def run_pagespeed(url, timeout=40):
    try:
        params = {
            "url": url,
            "strategy": "mobile",
            "category": "performance",
        }
        api_key = os.environ.get("PAGESPEED_API_KEY")
        if api_key:
            params["key"] = api_key
        try:
            response = requests.get(
                "https://www.googleapis.com/pagespeedonline/v5/runPagespeed",
                params=params,
                timeout=timeout,
            )
        except requests.exceptions.Timeout:
            try:
                if isinstance(timeout, float) and timeout.is_integer():
                    timeout_text = str(int(timeout))
                else:
                    timeout_text = str(timeout)
            except Exception:
                timeout_text = "40"
            return {
                "score": None,
                "top_issues": [],
                "error": "timeout after " + timeout_text + "s",
            }
        except requests.exceptions.RequestException as exc:
            return {
                "score": None,
                "top_issues": [],
                "error": exc.__class__.__name__,
            }
        if response.status_code != 200:
            return {
                "score": None,
                "top_issues": [],
                "error": "HTTP " + str(response.status_code),
            }
        try:
            data = response.json()
        except Exception:
            return {
                "score": None,
                "top_issues": [],
                "error": "invalid JSON",
            }
        try:
            if not isinstance(data, dict):
                raise ValueError("missing data")
            lighthouse = data.get("lighthouseResult")
            if not isinstance(lighthouse, dict):
                raise ValueError("missing data")
            categories = lighthouse.get("categories")
            if not isinstance(categories, dict):
                raise ValueError("missing data")
            performance = categories.get("performance")
            if not isinstance(performance, dict):
                raise ValueError("missing data")
            score_value = performance.get("score")
            if isinstance(score_value, bool) or not isinstance(score_value, (int, float)):
                raise ValueError("missing data")
            score = int(round(score_value * 100))
            if score < 0:
                score = 0
            if score > 100:
                score = 100
        except Exception:
            return {
                "score": None,
                "top_issues": [],
                "error": "missing data",
            }
        candidates = []
        try:
            audits = lighthouse.get("audits")
            if isinstance(audits, dict):
                audit_items = list(audits.values())
            elif isinstance(audits, list):
                audit_items = audits
            else:
                audit_items = []
            for audit in audit_items:
                try:
                    if not isinstance(audit, dict):
                        continue
                    audit_score = audit.get("score")
                    if isinstance(audit_score, bool) or not isinstance(audit_score, (int, float)):
                        continue
                    if audit_score < 0.5:
                        title = audit.get("title")
                        if isinstance(title, str) and title:
                            candidates.append((float(audit_score), title))
                except Exception:
                    continue
        except Exception:
            candidates = []
        try:
            candidates.sort(key=lambda item: (item[0], item[1]))
        except Exception:
            pass
        top_issues = [title for _score, title in candidates[:3]]
        return {
            "score": score,
            "top_issues": top_issues,
            "error": None,
        }
    except Exception as exc:
        return {
            "score": None,
            "top_issues": [],
            "error": exc.__class__.__name__,
        }
