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

Not every single joint function and variant needs to be documented. Better a few quality ones that many bad ones.

Joints on this page are loosely tagged by the following so that they can be easily filtered by the user.

1. arrangement type (butt, cross, etc)
2. basic, main, variant: basic for basic_ joints, main for the main variant of a joint, variant for variants of a main joint. If in doubt, prefer main over variant.
3. joint name sans variant

## joint diagrams

The joint diagrams are a key resource to help the user understand how to author each joint to their needs. The process for making one is as follows:

- make a list of joints and pick one to work on
- check for notes in the joint_diagram_notes.txt file
- review the joint API, it's patterns, and how it's actualy used in a frame.
- take a screenshot of the joint patterns and analyze it
- using the standard pattern constructors, render the joint and add measurements to it
- generate screenshots of the joint with mesaurements using standard angles 
- save your joint diagram helper functions somewhere in the .claude folder for future use and reference, but don't be afraid to rewrite these in general

### standard joint diagaram angles guidance

TODO please author this for me agent. The current screenshots are pretty good in general, but sometimes the angle flips are a little confusing and unclear and some joints could show more angles.

## gathering feedback

after generating a round of joints, create a local html page preview that allows ME to leave comments on each joint so we can make updates to it. The comment blob can get copied to clipboard. The comments should get saved to cache in case I can't do it all at once. When reviewing comments, try your best to extract the general requirements for that joint's diagram and update the ongoing version controlled list of notes that you will refer to when regenerating joint pages in the future.