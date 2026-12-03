def compute_grade(facts):
    try:
        findings = []
        checklist = []
        if isinstance(facts, dict):
            findings_value = facts.get("findings", [])
            checklist_value = facts.get("checklist", [])
            if isinstance(findings_value, list):
                findings = findings_value
            if isinstance(checklist_value, list):
                checklist = checklist_value
        critical = 0
        important = 0
        minor = 0
        for item in findings:
            if isinstance(item, dict):
                severity = item.get("severity")
                if severity == "SUPER_HIGH":
                    critical += 1
                elif severity == "MEDIUM":
                    important += 1
                elif severity == "LOW":
                    minor += 1
        met = 0
        failed = 0
        not_checked = 0
        for item in checklist:
            if isinstance(item, dict):
                status = item.get("status")
                if status == "pass":
                    met += 1
                elif status == "fail":
                    failed += 1
                elif status == "not_checked":
                    not_checked += 1
        checked = met + failed
        if checked > 0:
            share_met = round(met / checked, 2)
        else:
            share_met = 0
        critical_noun = "problem" if critical == 1 else "problems"
        if checked == 0:
            grade = "AT RISK"
            one_line = "The site could not be inspected; {} critical {}, {} important, {} minor; {} of {} requirements met.".format(critical, critical_noun, important, minor, met, checked)
        else:
            if critical >= 3 or share_met < 0.5:
                grade = "FAILING"
            elif critical >= 1:
                grade = "AT RISK"
            elif important >= 3 or share_met < 0.8:
                grade = "NEEDS WORK"
            elif important >= 1 or minor > 5:
                grade = "GOOD"
            else:
                grade = "EXCELLENT"
            one_line = "{} critical {}, {} important, {} minor; {} of {} requirements met.".format(critical, critical_noun, important, minor, met, checked)
        if grade == "FAILING" or grade == "AT RISK":
            tone = "bad"
        elif grade == "NEEDS WORK":
            tone = "warn"
        else:
            tone = "good"
        return {
            "grade": grade,
            "tone": tone,
            "critical": critical,
            "important": important,
            "minor": minor,
            "met": met,
            "checked": checked,
            "not_checked": not_checked,
            "share_met": share_met,
            "one_line": one_line,
        }
    except Exception:
        return {
            "grade": "AT RISK",
            "tone": "bad",
            "critical": 0,
            "important": 0,
            "minor": 0,
            "met": 0,
            "checked": 0,
            "not_checked": 0,
            "share_met": 0,
            "one_line": "The site could not be inspected; 0 critical problems, 0 important, 0 minor; 0 of 0 requirements met.",
        }
