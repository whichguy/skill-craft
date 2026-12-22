---
bump: patch
---
The architecture-v4 `review-packet` frame matches ShipLoop's current plan-stage Improve review again: its 19 guide
locators come from the review's handoff and its Improve prompt is current. Results on it are not comparable with rounds
that used the earlier frame (source a99ba114577c). `make_packet_frame.py` now writes the same bytes on every run and
stops without writing when it finds no guide locator.
