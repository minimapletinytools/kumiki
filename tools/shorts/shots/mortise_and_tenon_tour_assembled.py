"""The joints of `mortise_and_tenon_tour` put together, smaller and high in the picture, to lay over it."""

from dataclasses import replace

from tools.shorts.shots.mortise_and_tenon_tour import SHOT as APART

SHOT = replace(APART, name="mortise_and_tenon_tour_assembled", start=replace(APART.start, assembly=0, zoom=0.6),
               lift=0.151)
