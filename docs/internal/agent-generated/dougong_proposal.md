<!-- 🤖🤖🤖🤖🤖🤖 -->
# Proposal: dou gong (斗栱) in kumiki

> **AGENT-GENERATED proposal, for review.** Nothing here is in the library yet. The prototype it
> refers to is `hidden_structures/development/dougong_prototype.py`.

Dou gong are the bracket sets between a column (or a beam) and the roof of a Chinese timber
building: blocks (斗, dou) and arms (栱, gong) stacked in tiers, each tier reaching further out.
This proposes joints for the pieces and `make_*` functions that assemble whole sets.

## Summary

- A set is a small number of piece types, sized by one module, meeting at **three kinds of
  junction**. Two of the three are cuts kumiki already makes.
- A prototype builds four configurations from existing joints only. A two-step set is 49 pieces
  and builds in 0.1 s; all four render in about 20 s.
- Proposed: four joints, three decorative cuts, a proportions table, and one general assembler
  for the orthogonal sets, with named wrappers for the traditional configurations.
- Recommended first target: Song-dynasty all-arm sets (卷頭造). Their dimensions and notch depths
  come from the primary text. Inclined arms (昂, ang) and corner sets come later.

## How a set is put together

### The module

Everything is a multiple of one unit.

- **Song** (Yingzao Fashi, 營造法式, 1103): the unit is the *fen* (份). A standard arm section
  (材, cai) is 15 fen high by 10 thick. The filler between tiers (栔, zhi) is 6 fen, and a
  full-depth arm (足材, zucai) is 21. There are eight grades, from 0.6 to 0.3 cun per fen (about
  19 to 10 mm).
- **Qing** (Gongcheng Zuofa, 工程做法, 1734): the unit is the *doukou* (斗口), the width of the cap
  block's mouth. One doukou is 10 fen. A single section is 1.4 by 1, a full one 2 by 1.

The two differ in a few proportions (arm height 15 or 14, tier rise 21 or 20, cap block 32 or 30
square), not in how the pieces go together.

### The pieces (Song, in fen)

| Piece | Size | Notes |
|---|---|---|
| 櫨斗 ludou, cap block | 32 x 32 x 20 | ear 8, waist 4, foot 8; mouth 10 wide, 8 deep, crossed or one way; foot bevels in 4 a side |
| 交互斗 jiaohudou | 18 x 16 x 10 | on the ends of projecting arms; crossed mouth 10 x 4; ear 4, waist 2, foot 4 |
| 齊心斗 qixindou | 16 x 16 x 10 | at an arm's center; one-way mouth |
| 散斗 sandou | 16 x 14 x 10 | at an arm's ends; one-way mouth |
| 華栱 huagong | 72 long, 15 or 21 x 10 | projects square to the wall; one per step |
| 泥道栱 nidaogong | 62 long, 15 x 10 | along the wall, in the cap block |
| 瓜子栱 guazigong | 62 long | along the wall, on a step |
| 慢栱 mangong | 92 long | the second tier, over a 62 arm |
| 令栱 linggong | 72 long | on the outermost step |
| 耍頭 shuatou | 21 x 10, 25 past the last block | nose piece, over the last projecting arm |
| 襯方頭 chenfangtou | 15 x 10 | top filler, over the nose piece |
| 方 fang | 15 x 10 | tie beams, running from set to set over each row of arms |
| 昂 ang | 15 x 10 | slanting lever arm, in place of the upper projecting arms |

A tier rises 21 fen: 15 of arm and 6 of block (waist and foot). A step projects 30 fen.

**Arm ends (卷殺, juansha)** are facets, not a curve. The top 6 fen of the end stays square. The
lower 9 fen and a length of the underside are each divided into the same number of parts, and
chords are cut between them: 4 facets of 4 fen on huagong and guazigong, 4 of 3.5 on nidaogong,
4 of 3 on mangong, 5 of 4 on linggong.

### The three junctions

1. **Arm in a block's mouth.** The arm drops in and bears on the waist. The ears hold it sideways.
2. **Arm crossing arm.** The arm along the wall is notched from the top, 10 deep and 8 wide. The
   projecting arm is notched from the bottom, 5 deep, and relieved 1 fen on each side (子蔭) so
   that an 8 fen web sits in the 8 fen notch. The arm along the wall goes in first. Qing practice
   has the same sense: members along the facade are notched from above, those across it from below.
3. **Block on an arm.** The block sits on a flat seat and is held by a dowel.

### The configurations

Sets differ along three lines:

- **Where they sit:** on a column (柱頭鋪作), between columns on the tie beam (補間鋪作), or on a
  corner column (轉角鋪作).
- **How many steps they project:** none (把頭絞項造; Qing 一斗三升), one with no arm on it (斗口跳),
  then one to five (四鋪作 to 八鋪作; Qing 三踩 to 十一踩). The Song name counts steps plus three.
- **How full they are:** an arm along the wall on every step (計心) or some steps left bare
  (偷心); one tier of such arms (單栱) or two (重栱).

The Yingzao Fashi lists the pieces of each. A two-step set with two tiers on every step
(五鋪作, 重栱計心, all arms) has 2 huagong, 1 nidaogong, 2 guazigong, 3 mangong, 2 linggong,
1 shuatou, 1 chenfangtou, 1 ludou, 4 jiaohudou, 8 qixindou and 16 sandou.

## What the prototype shows

`hidden_structures/development/dougong_prototype.py` builds the sets in the pull request's
pictures: no step, one step, two steps, and a bay with a set on each column and one between.

| Junction | Made with |
|---|---|
| Arm crossing arm | `cut_cross_lap_joint`, `cut_ratio` 2/3, `timber_1_mouth_width` 8 fen. The diagonal relief gives the 1 fen side relief. |
| Arm in a block's mouth | `cut_free_house_joint`, the block housing whatever sits in it |
| Arm ends | `cut_practice_path_extrusion_corner_end_decoration` with the facet polyline |
| Block foot | four half-spaces, by hand |
| Block on an arm | nothing: the blocks only rest |

What it leaves out, and what that says the real joints need:

- **Assembly.** The housings declare no way out, so the solver cannot take a set apart. Every
  junction here separates straight up, tier by tier; the joints should say so.
- **Dowels** under the blocks.
- **Full-depth projecting arms.** The prototype's are all 15 fen, which leaves a 6 fen gap between
  tiers. Column sets use 21 fen arms with the block seats cut down into them.
- **The top-edge relief (栱眼)** between an arm's blocks, 3 fen deep.
- **Ear tabs (隔口包耳)**, 2 x 1.5 fen, across the projecting slot of four-eared blocks.
- **Center blocks.** The prototype puts a block on every crossing that carries something. The
  text is more particular about where a qixindou goes.

## The corner set (轉角鋪作)

The set on a corner column has a diagonal arm (角華栱) out over the corner, and its other arms
turn the corner: each is an arm along one wall and, past the crossing, a projecting arm of the
other (列栱). Three members cross in the cap block.

The Yingzao Fashi draws every piece with its notches in juan 30 (絞割鋪作栱昂枓等所用卯口). Read
with the notch depths of juan 4, the crossing is three layers:

| Member | Notched | Keeps at the crossing |
|---|---|---|
| Arm along one wall | from the top, deep | the bottom 5 fen |
| Arm along the other wall | from the bottom 5 and from the top | the 5 fen above that |
| Diagonal arm | from the bottom 10, one wide notch over both | everything above 10 |

- The drawings show the two turning arms as a pair, one with a deep slot from the top and one
  notched top and bottom, and the diagonal arm with one wide notch underneath.
- The corner cap block (36 square) has the crossed mouth and one diagonal slot, which cuts through
  the two ears on the diagonal.
- The arms' block seats are drawn with a small rectangular hole each: the dowels.
- On upper tiers the diagonal arm has a notch for each pair of arms it passes over: at the center
  and at each step, where the two walls' rows meet on the diagonal.

`dougong_corner_crossing` in the prototype builds the first tier this way from three
`cut_cross_lap_joint` calls, two of them at 45 degrees. The pieces do not overlap, and each owns
its 5 fen at the center.

Not inferred: the widths of the notches where the diagonal passes (the prototype's are exactly the
diagonal's footprint), the ear tabs in the diagonal slot, and the corner ang and the you'ang (由昂)
above it, which are drawn but slant. The drawings are freehand and carry no dimensions, and this
reading is from the Siku Quanshu copy of them.

## Proposed API

A new folder, `kumiki/joints/workshop/dougong/`, with patterns in `patterns/dougong/`.

### Proportions

```python
@dataclass(frozen=True)
class DouGongProportions:
    """The sizes of a set's pieces, in modules."""
    arm_height: Numeric            # 15 Song, 14 Qing
    arm_thickness: Numeric         # 10
    tier_rise: Numeric             # 21 Song, 20 Qing
    step: Numeric                  # 30
    cap_block: DouProportions      # plan size, ear, waist, foot, foot inset
    ...

SONG_DOU_GONG_PROPORTIONS = DouGongProportions(...)
QING_DOU_GONG_PROPORTIONS = DouGongProportions(...)
```

Functions take the proportions and a `module: Numeric` length (one fen), which a frame can
declare as a Kiwari.

### Joints

| Function | Timbers | Cuts |
|---|---|---|
| `cut_practice_dou_mouth_joint` | a block and one arm or tie beam | a one-way mouth; the arm is not cut |
| `cut_practice_dou_cross_mouth_joint` | a block and two crossed arms (`CrossCapJointTimberArrangement`) | a crossed mouth, and the lap between the arms |
| `cut_practice_gong_cross_lap_joint` | two crossed arms (`CrossJointTimberArrangement`) | the notch from above, the notch from below and the side relief |
| `cut_practice_dou_seat_joint` | a block on an arm | a dowel and its two holes; with a full-depth arm, the seat cut into it |

Each sets an upward assembly freedom and marks print clearance on the mouth and the notch.

### Decorative cuts

- `cut_practice_juansha_end_decoration(timber, end, facets, facet_length, kept_height)`
- `cut_practice_gongyan_decoration(timber, seats, depth)`: the relief between the block seats.
- `cut_practice_dou_foot_decoration(timber, foot_height, inset)`

### Assemblers

One general function for the orthogonal sets, returning the pieces and one compound joint, in the
way of `make_practice_simple_well_floor`:

```python
def make_practice_juan_tou_dou_gong(
    seat: Transform,                  # center of the cap block's base; +x along the wall, +y out
    module: Numeric,
    steps_out: int,
    steps_in: Optional[int] = None,   # None matches steps_out
    arm_tiers: int = 2,               # 1 單栱, 2 重栱
    bare_steps: Sequence[int] = (),   # steps left without arms along the wall (偷心)
    tie_beams: Optional[Mapping[Tuple[int, int], TimberLike]] = None,
    proportions: DouGongProportions = SONG_DOU_GONG_PROPORTIONS,
    path: str = "dou_gong",
) -> Tuple[DouGongSet, Joint]:
```

- `tie_beams` are the caller's own, keyed by (row, tier), so neighboring sets share them as in the
  prototype's bay. Without them the set is made without tie beams.
- `DouGongSet` holds the pieces by name (`cap_block`, `arms_along[row][tier]`, `arms_across[tier]`,
  `blocks`), so a frame can join its own beams and purlins to them.

Named wrappers for the traditional configurations, each a few lines:

- `make_practice_ba_tou_jiao_xiang_dou_gong`: no step.
- `make_practice_dou_kou_tiao_dou_gong`: one step, nothing on it.
- `make_practice_si_puzuo_dou_gong` to `make_practice_ba_puzuo_dou_gong`: one to five steps.

Chinese names get aliases under the same rules as the Japanese ones: one in characters, one in
pinyin, from a source.

### Order of work

1. Proportions, the three decorative cuts, the mouth and lap joints, the no-step set.
2. The general assembler, with dowels and assembly freedoms, and a `patterns/structures/` example
   of a bay.
3. Full-depth projecting arms and column sets, where a beam replaces the inner arms.
4. Qing proportions and the false ang (a level member with a carved beak).
5. The Song inclined ang.
6. Corner sets: the three-way crossing above, arms that turn the corner, and the corner ang.

## Open questions

- **Song or Qing first.** Song is recommended: its numbers are from the primary text and whole
  fen. The Qing notch depths, dowel sizes, beak layout and arm-end facet lengths were not found
  online; they are in Ma Bingjian, 《中国古建筑木作营造技术》, pp. 232-260.
- **The projecting arm's notch width.** The text gives 20 fen; Liu Dunzhen emends it to 16. It
  should be a parameter.
- **Numbers the text does not give:** seat lengths, dowel sizes, the ang's slope (about 3 in 11
  is cited from surviving buildings). Parameters with defaults.
- **Block grain.** Not established which way the grain runs in a block. kumiki ties grain to a
  timber's length, and the prototype stands the blocks on end.
- **The juansha construction** follows the usual reading of the text. Worth checking against the
  drawings in Liang Sicheng, 《營造法式註釋》.

## Sources

- Yingzao Fashi, juan 4, 5, 17 and 18: <https://zh.wikisource.org/wiki/營造法式/第四卷>. The
  Song sizes, notches and piece counts above are from this text.
- Yingzao Fashi, juan 30, the carpentry drawings: `File:CADAL06051724 營造法式·卷三十~卷三十二.djvu` on
  Wikimedia Commons, pages 18-28 (the pieces and their notches) and 34-37 (corner sets in elevation).
- Collation of juan 4 with Liu Dunzhen's emendations: <https://www.daowen.com/lilun/1905382.html>
- Qing sizes, second-hand: quotations of Gongcheng Zuofa juan 28
  (<https://www.sohu.com/a/253249230_617491>) and <https://chinesejoinery.com/zh/joints/pingshenke/>,
  which cites Ma Bingjian and has per-part STL files under CC BY 4.0.
- <https://github.com/ShaoqinHou/dougong-viewer>: Song sets generated from the same rules, in
  Python, with a sourced sheet of dimensions. It has no license file, so it is a reference only.
