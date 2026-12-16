#!/usr/bin/env python3
"""Core data model, memoized scoring engine, and Go/No-Go gating logic for QFD Matrix Builder."""

DEFAULT_DATA = {
    "title": "COMPONENT DESIGN TRADE STUDY",
    "options": ["A", "B", "C"],
    "criteria": [
        # Design Section
        {"category": "Design", "name": "Operating Temperature Range", "requirement": "32-145F", "weight": None, "go_no_go": "Y", "scores": {"A": "PASS", "B": "PASS", "C": "PASS"}, "ranking_notes": ""},
        {"category": "Design", "name": "Component Weight", "requirement": "7.5-8.5oz", "weight": 9, "go_no_go": "Y", "scores": {"A": 9, "B": 9, "C": 9}, "ranking_notes": "1: >8.5oz, 3: <7.5oz, 9: 7.5-8.5oz"},
        {"category": "Design", "name": "Single Piece", "requirement": "Yes", "weight": None, "go_no_go": "Y", "scores": {"A": "PASS", "B": "PASS", "C": "PASS"}, "ranking_notes": ""},
        {"category": "Design", "name": "Total Length", "requirement": "15 in", "weight": 9, "go_no_go": "N", "scores": {"A": 9, "B": 9, "C": 3}, "ranking_notes": "1: <14 in, 3: >16 in, 9: 14-16 in"},
        {"category": "Design", "name": "Total Width", "requirement": "8 in", "weight": 3, "go_no_go": "N", "scores": {"A": 9, "B": 3, "C": 1}, "ranking_notes": "1: <7 in, 3: >9 in, 9: 7-9 in"},
        {"category": "Design", "name": "Total Thickness", "requirement": "0.8 in", "weight": 1, "go_no_go": "N", "scores": {"A": 9, "B": 9, "C": 3}, "ranking_notes": "1: >0.8 in, 3: 0.6-0.8 in, 9: <0.6 in"},
        # Structural Section
        {"category": "Structural", "name": "Compressive Strength", "requirement": "12 ksi", "weight": 3, "go_no_go": "Y", "scores": {"A": 9, "B": 3, "C": 1}, "ranking_notes": "1: <5 ksi, 3: 5-12 ksi, 9: >12 ksi"},
        {"category": "Structural", "name": "Stiffness/Modulus", "requirement": "10 msi", "weight": 9, "go_no_go": "Y", "scores": {"A": 9, "B": 3, "C": 1}, "ranking_notes": "1: <10 msi, 3: 10-15 msi, 9: >15 msi"},
        {"category": "Structural", "name": "Impact Resistance", "requirement": "20 in-lb", "weight": 9, "go_no_go": "N", "scores": {"A": 3, "B": 9, "C": 9}, "ranking_notes": "1: <15 in-lb, 3: 15-20 in-lb, 9: >20 in-lb"},
        {"category": "Structural", "name": "Fatigue Life", "requirement": "1 mil impacts", "weight": 3, "go_no_go": "N", "scores": {"A": 9, "B": 9, "C": 3}, "ranking_notes": "1: >800K impacts, 3: >900K impacts, 9: >1 mil impacts"},
        # Manufacturing Section
        {"category": "Manufacturing", "name": "Process", "requirement": "Hand-layup", "weight": None, "go_no_go": "Y", "scores": {"A": "PASS", "B": "PASS", "C": "PASS"}, "ranking_notes": ""},
        {"category": "Manufacturing", "name": "Cure Temp", "requirement": "180F", "weight": None, "go_no_go": "Y", "scores": {"A": "PASS", "B": "PASS", "C": "PASS"}, "ranking_notes": ""},
        {"category": "Manufacturing", "name": "Scrap Rate", "requirement": "20%", "weight": 9, "go_no_go": "N", "scores": {"A": 3, "B": 9, "C": 9}, "ranking_notes": "1: >30%, 3: 30-20%, 9: <20%"},
        {"category": "Manufacturing", "name": "Cycle Time", "requirement": "30 min", "weight": 9, "go_no_go": "Y", "scores": {"A": 3, "B": 9, "C": 9}, "ranking_notes": "1: 10-20 min, 3: 20-30 min, 9: 30-40 min"},
        {"category": "Manufacturing", "name": "Post-Machining Time", "requirement": "15 min", "weight": 3, "go_no_go": "N", "scores": {"A": 3, "B": 9, "C": 9}, "ranking_notes": "1: >20 min, 3: 10-20 min, 9: <10min"},
        # Program Section
        {"category": "Program", "name": "Aesthetics", "requirement": "", "weight": 3, "go_no_go": "N", "scores": {"A": None, "B": None, "C": None}, "ranking_notes": "Subjective"},
        {"category": "Program", "name": "Cost (labor & materials)", "requirement": "$2,000", "weight": 9, "go_no_go": "Y", "scores": {"A": 1, "B": 9, "C": 9}, "ranking_notes": "1: >$2,500, 3: $2,000-2,500, 9: <$2,000"},
        {"category": "Program", "name": "Production Cost", "requirement": "$75", "weight": 9, "go_no_go": "Y", "scores": {"A": 1, "B": 3, "C": 9}, "ranking_notes": "1: >$75, 3: $60-75, 9: <$60"},
        {"category": "Program", "name": "Assembly Time", "requirement": "30 min", "weight": 3, "go_no_go": "N", "scores": {"A": 3, "B": 9, "C": 9}, "ranking_notes": "1: >30 min, 3: 20-30 min, 9: <20 min"},
        {"category": "Program", "name": "Regulation Compliance", "requirement": "", "weight": 9, "go_no_go": "Y", "scores": {"A": 9, "B": 9, "C": 9}, "ranking_notes": "Needed for Competition"},
    ],
}


class QFDModel:
    """Stores QFD criteria, alternatives, and enforces strict Go/No-Go gating."""

    def __init__(self, data=None):
        self.title = "NEW QFD DECISION MATRIX"
        self.options = ["Option 1", "Option 2"]
        self.criteria = []
        self._rev = 0
        self._totals_cache = None
        self._cat_cache = None
        if data:
            self.load_dict(data)

    def invalidate_cache(self):
        self._rev += 1
        self._totals_cache = None
        self._cat_cache = None

    def load_dict(self, data):
        self.title = data.get("title", "QFD DECISION MATRIX")
        self.options = list(data.get("options", ["Option 1", "Option 2"]))
        self.criteria = [
            {
                "category": item.get("category", "General"),
                "name": item.get("name", ""),
                "requirement": item.get("requirement", ""),
                "weight": item.get("weight", None),
                "go_no_go": item.get("go_no_go", "N"),
                "scores": {opt: item.get("scores", {}).get(opt, None) for opt in self.options},
                "ranking_notes": item.get("ranking_notes", ""),
            }
            for item in data.get("criteria", [])
        ]
        self.invalidate_cache()

    def to_dict(self):
        return {"title": self.title, "options": self.options, "criteria": self.criteria}

    @staticmethod
    def is_gate_failed(score_val):
        """Strict Go/No-Go check: numeric <= 0 or 'FAIL'/blank/None fails."""
        if score_val is None:
            return True
        if isinstance(score_val, str):
            return score_val.strip().upper() in ("", "FAIL", "NO-GO", "N", "0")
        return float(score_val) <= 0.0

    def calculate_totals(self):
        """Computes weighted scores, max possible score, and Go/No-Go failure lists (memoized)."""
        if self._totals_cache is not None and self._totals_cache[0] == self._rev:
            return self._totals_cache[1]

        totals = {opt: 0.0 for opt in self.options}
        max_possible = 0.0
        failures = {opt: [] for opt in self.options}

        for crit in self.criteria:
            w = crit.get("weight")
            is_gng = crit.get("go_no_go") == "Y"
            if w is not None:
                max_possible += float(w) * 9.0

            scores = crit["scores"]
            for opt in self.options:
                s = scores.get(opt)
                if w is not None and isinstance(s, (int, float)):
                    totals[opt] += float(w) * float(s)
                if is_gng and self.is_gate_failed(s):
                    failures[opt].append(crit["name"] or "Unnamed Gate")

        result = (totals, max_possible, failures)
        self._totals_cache = (self._rev, result)
        return result

    def evaluate_margin_of_error(self, threshold_pct=10.0):
        """Evaluates eligible candidates within `threshold_pct` of the top eligible score."""
        totals, _, failures = self.calculate_totals()
        eligible = [o for o in self.options if not failures[o]]
        ranked = sorted(eligible, key=lambda o: totals[o], reverse=True)

        if not ranked or totals[ranked[0]] <= 0:
            return {
                "ranked": ranked,
                "best_score": totals[ranked[0]] if ranked else None,
                "contenders": [],
                "close_pairs": [],
                "spread_pct": {},
            }

        best_score = totals[ranked[0]]
        spread_pct, contenders, close_pairs = {}, [], []
        for opt in ranked:
            rel_diff = ((best_score - totals[opt]) / best_score) * 100.0
            spread_pct[opt] = rel_diff
            if rel_diff <= threshold_pct + 1e-9:
                contenders.append(opt)

        for i in range(len(ranked)):
            for j in range(i + 1, len(ranked)):
                hi_opt, lo_opt = ranked[i], ranked[j]
                if totals[hi_opt] > 0:
                    pair_diff = ((totals[hi_opt] - totals[lo_opt]) / totals[hi_opt]) * 100.0
                    if pair_diff <= threshold_pct + 1e-9:
                        close_pairs.append((hi_opt, lo_opt, pair_diff))

        return {
            "ranked": ranked,
            "best_score": best_score,
            "contenders": contenders,
            "close_pairs": close_pairs,
            "spread_pct": spread_pct,
        }

    def calculate_category_weights(self):
        """Returns per-category weight sums, max score points, relative percentages, and two-tier status."""
        if self._cat_cache is not None and self._cat_cache[0] == self._rev:
            return self._cat_cache[1]

        cat_weights = {}
        total_weight = 0.0
        for crit in self.criteria:
            cat = (crit.get("category") or "General").strip() or "General"
            cat_weights.setdefault(cat, 0.0)
            w = crit.get("weight")
            if w is not None:
                val = float(w)
                cat_weights[cat] += val
                total_weight += val

        n_cats = len(cat_weights)
        if n_cats <= 1 or total_weight <= 0:
            high_limit = 101.0
            dominant_limit = 101.0
        elif n_cats == 2:
            high_limit = 65.0
            dominant_limit = 75.0
        else:
            equal_share = 100.0 / n_cats
            high_limit = min(45.0, equal_share * 1.5)
            dominant_limit = min(50.0, equal_share * 2.0)

        breakdown = []
        for cat, w_sum in cat_weights.items():
            pct = (w_sum / total_weight * 100.0) if total_weight > 0 else 0.0
            if pct >= dominant_limit - 1e-9:
                status = "dominant"
            elif pct >= high_limit - 1e-9:
                status = "high"
            else:
                status = "balanced"
            breakdown.append({
                "category": cat,
                "weight_points": w_sum,
                "max_score_points": w_sum * 9.0,
                "percentage": pct,
                "status": status,
                "high_limit": high_limit,
                "dominant_limit": dominant_limit,
                "category_count": n_cats,
            })

        result = (breakdown, total_weight)
        self._cat_cache = (self._rev, result)
        return result