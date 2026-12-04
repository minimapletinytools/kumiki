---
name: joint-doc-gen
description: generate joint docs for the website, update patterns, and update docstrings
---

Joint documentation is provided in 3 places

1. joint API docstrings (main source of truth)
2. joint patterns
3. the joints page on the website

Please first review `.github/instructions/authoring.instructions.md` which has guidance on authoring 1. and 2.

1. is largely hand writen and agent revised
2. is largely agent written and human reviewed
3. in its current state is almost entirely agent generated with a set of human annotations per joint to drive the generation.






# Generating joint pages for the website

The website contains 1 page with a grid of each joint and variant. The grid shows a picture of the complete joint in an exploded view. Clicking into each joint shows the following:

- the complete joint unexploded
- the complete joint exploded
- a split diagram showing each member in the joint with labels on its featurs matching the joint function arguments
- a description of the joint
- the joint signature
- a link to the joint API doc for that joint
- a link to the source code in github

In a later pass, we will also generate individual guide pages highlighting each joint and explaining a little bit about what it is, where it is used, and its variants. Those per-joint guide descriptions are intended for SEO rather than human reading, so optimize them for search discovery (common English and Japanese carpentry names, structural roles, and related woodworking terms) rather than prose polish.

Not every single joint function and variant needs to be documented. Better a few quality ones that many bad ones.

Joints on this page are loosely tagged by the following so that they can be easily filtered by the user.

1. arrangement type (butt, cross, etc)
2. basic, main, variant: basic for basic_ joints, main for the main variant of a joint, variant for variants of a main joint. If in doubt, prefer main over variant.
3. joint name sans variant

## joint diagrams

The joint diagrams are a key resource to help the user understand how to author each joint to their needs. The process for making one is as follows:

TODO
