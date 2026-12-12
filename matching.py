"""Rank stored portraits with the DIP filters. No web pages and no SQL."""

from __future__ import annotations

from PIL import Image

import dip


def confidence_band(score: float) -> str:
    if score >= 0.75:
        return "High"
    if score >= 0.55:
        return "Moderate"
    if score >= 0.35:
        return "Weak"
    return "Very weak"


def scan(query: Image.Image, enrolled: list[tuple[dict, Image.Image]], mode: str, ksize: int, sigma: float) -> dict:
    """Smooth the query and each enrolled portrait, then sort by ZNCC.

    `enrolled` is pairs of profile data and the opened portrait. This function
    does not read the database and does not build a web response.
    """
    kernels = dip.kernels_for(mode, ksize, sigma)
    display = dip.prepare_array(query, dip.DISPLAY_SIZE)
    display_stages = dip.apply_mode(display, mode, kernels)
    query_stages = dip.apply_mode(dip.prepare_array(query, dip.MATCH_SIZE), mode, kernels)
    query_gray = dip.to_gray(query_stages["final"])

    ranked = []
    for record, portrait in enrolled:
        stages = dip.apply_mode(dip.prepare_array(portrait, dip.MATCH_SIZE), mode, kernels)
        gray = dip.to_gray(stages["final"])
        ranked.append(
            {
                "record": record,
                "score": dip.zncc(query_gray, gray),
                "filtered": stages["final"],
                "gray": gray,
            }
        )
    ranked.sort(key=lambda item: item["score"], reverse=True)
    return {
        "kernels": kernels,
        "original": display,
        "stages": display_stages,
        "query_gray": query_gray,
        "ranked": ranked,
    }
