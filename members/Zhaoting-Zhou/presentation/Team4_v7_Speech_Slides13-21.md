# Team4 v7 — Speech Script, Slides 13–21

Length: about 750 words = about 6 min 15 s at a calm pace (120 words per minute). This is OVER the 5 min 30 s target; cuts still to be decided.
The [bracketed] sentence is optional. Pause 1 second at each slide change.

---

## Part 1 · English (final version)

### Slide 13 · Level 2 Data (~45 s)

Checking rules by hand is too slow, so we want the model to write and update the rules by itself. For that, we need new data. It also comes from real textbook figures: AnalogGenie, 1,044 figures from six analog textbooks.

We use four filters. We remove our development circuits, and the same circuits in other books. We remove duplicates. And we keep circuits with 2 to 40 devices, at least two of them MOS.

That leaves 401 figures in the rule pool, our only source for rules, and 56 test circuits. The test set is frozen, checked by hand, and never shown in any prompt.

### Slide 14 · Top 10 Learned Rules (~50 s)

From 150 of these figures, we learned 50 rules. Here are the top ten, ranked by votes.

We train in groups of 50. For each figure, Claude compares our L1 output with the original. It scores each rule that needs a change, explains why, changes the top-scored rule, and adds new rules if needed. Then L2 redraws it, and Claude scores and edits again. That drawing is the starting point for the next L2 loop. Each figure gets three loops.

We cap the rules at 50, so they don't keep piling up. 19 have a code check. The other 31 are only in the prompt.

### Slide 15 · Iteration 4: Fix the Learning Loop (~40 s)

While testing, we found a problem in the learning loop. On ag-1010, a learned rule with a high weight ranked above the symmetry repair, used up all the rounds, and left a symmetry fault.

We made three fixes. Symmetry repairs always go first. Edits that lower similarity are undone. And we removed seven rules that were never confirmed.

After that, batch three had zero symmetry problems. And figures that got worse dropped from 11 to 6.

### Slide 16 · Held-out Test (~50 s)

Now the main test. First, we freeze the rule file. The agents draw blind: no image, no test id. Then a fresh agent rates each drawing from 1 to 5, with the names hidden.

A, B and C are our earlier code. E is the current base code. G to H add the learned rules.

The real gain comes from the new base code: 3.00, up from 2.46. The learned rules give 3.02. No clear gain, and no clear drop. To be honest, this was disappointing.

The gaps left are global, like which side the ports are on. L2 only makes local edits. A global change adds crossings, so the gate refuses it.

### Slide 17 · Example ag-836, 2 → 4 (~35 s)

This is a good example: the new L2 rules can change the drawing. But a change is not always better.

First, ag-836, a current mirror. The base L2 puts the output on the left: 2 out of 5. With learned rule A43, "outputs on the right side", the code swaps three pairs of devices. Now the output is on the right, like in the book, and the score goes up to 4.

### Slide 18 · Example ag-960, stays 3 (~35 s)

But this is not the usual case. On ag-960, rule A21 says resistors should be flat, like in the book. It asked eight times to rotate a resistor, but the gate said no every time. So the drawing stayed the same: 3 out of 5.

This is common. 38 of the 56 test drawings are the same with or without the learned rules. That is why the average only moves from 3.00 to 3.02. This is also what we want to improve next.

### Slide 19 · Four Stages in Numbers (~45 s)

Besides the test set, we also checked our 20 development circuits. This table shows all four stages.

Each stage makes its biggest gain over the stage before it, in the highlighted cells. L1 cuts problems from 168 to 93. L2 version 1 lifts the base rubric to 0.955. Version 2 lifts the learned-rule score to 0.87.

But the learned-rule scores are clearly lower than the base-rule scores. Maybe it is the gate, maybe something else. We don't fully understand it yet.

### Slide 20 · Summary (~50 s)

To sum up.

What worked: code owns the connections, so every drawing reads back exactly. L1 cuts problems by about half. The new base L2 moved similarity from 2.46 to 3.00. And our tests were clean.

What didn't: fewer problems does not mean closer to the book, as we saw with ag-740. The learned rules gave no clear gain, because global choices cannot be fixed by local edits. [And hard circuits are still far from the book.]

Next: use the learned rules in L1 placement, where global choices are made; use a vision model to learn how figures look; and let L2 edit by looking at the picture.

### Slide 21 · Questions (~10 s)

That's all from us. Our code is on GitHub. Thank you. We are happy to take your questions.

---

## Part 2 · 中文审核稿（与英文逐段对应；【】= 英文稿里的可选句）

### 第 13 页 · Level 2 数据（约 45 秒）

因为人工审核规则过慢，我们计划让模型自己总结并更新规则，这就需要一个新的数据集。

新数据集同样来自真正的教科书插图，所以我们用 AnalogGenie：1,044 张图，来自 6 本不同的模拟电路教科书。

我们用了四个筛选条件。删掉开发用过的电路，以及别的书里画的同一个电路。删掉重复的。只保留 2 到 40 个器件、且至少有两个 MOS 管的电路。

最后剩下 401 张图作为规则池，这是我们学规则的唯一来源；另外还有 56 个测试电路。测试集已冻结、人工检查过，从不出现在任何提示词里。

### 第 14 页 · 学到的前 10 条规则（约 40 秒）

我们从其中 150 张图学到了 50 条规则。这里是前 10 条，按有多少张图"投票"支持来排序。
我们会把数据集以50个数据为一组进行训练，我们将一个数据经过L1的输出结果与原图对比，Claude会给出结论修改建议，并对每个需要修改的规则进行打分并说明原因，同时改动评分最高的规则，按需要新建新的规则。接着L1输出结果会经过L2得到新的输出，Claude重复打分和修改。这一轮L2的输出又会被当作初始L1的输出进入L2循环，得到新的输出。每张图片经历三次循环。

我们设定规则上限是50条，防止新规则被无限制提出。其中19条规则有代码检查；另外 31 条只作为prompt。

### 第 15 页 · 第 4 轮迭代：修学习循环（约 40 秒）

测试时我们发现学习循环有个问题。在 ag-1010 上，一条权重很高的学到的规则排到了对称修复前面，把所有轮次用光了，留下了一个对称性错误。

我们做了三个修复：对称修复永远排第一；让相似度下降的修改会被撤销；删掉 7 条从没被确认过的规则。

之后第三批里对称问题为零，变差的图从 11 张降到 6 张。

### 第 16 页 · 留出测试（约 55 秒）

现在是主要测试。先冻结规则文件。agent 盲画：不给图片，不给测试编号。然后一个全新的 agent 给每张图打 1 到 5 分，名字是隐藏的。

A、B、C 是我们早期的代码，E 是现在的基础代码，G 到 H 加了学到的规则。

真正的提升来自新的基础代码：3.00，原来是 2.46。学到的规则得 3.02，没有明显提升，也没有明显的下降，这是令人遗憾的。

剩下的差距是全局的，比如端口在哪一边。L2 只做局部修改，而全局改动会增加交叉，所以 gate 拒绝了。

### 第 17 页 · 例子 ag-836，2 → 4（约 35 秒）

这是一个正面测试例子，说明L2新的规则会改变图片，但不一定变好。

第一个是 ag-836，一个电流镜。基础 L2 把输出放在左边，得 2 分。用了学到的规则 A43"输出在右边"以后，代码交换了三对器件。现在输出在右边，和书上一样，分数升到 4 分。

### 第 18 页 · 例子 ag-960，保持 3 分（约 35 秒）

但这不是常见情况。比如在 ag-960 上，规则 A21 说电阻应该横着画，和书上一样。它 8 次要求旋转电阻，但 gate 全部拒绝。所以图没有变化：两次都是 3 分。

这很常见。56 张测试图里有 38 张加不加规则都一样。这就是为什么平均分只从 3.00 变到 3.02。这也是我们接下来想要改进的目标。

### 第 19 页 · 四个阶段的数字（约 35 秒）

我们用了测试集测试并生成报告，但是我们也想看到在用于开发的数据集上结果会如何，这张表是四个阶段在 20 个开发电路上的结果。

每个阶段都在相比上一个阶段改进最多，就是高亮的格子。L1 把问题从 168 降到 93。L2 第 1 版把基础评分提到 0.955。第 2 版把学到规则的分数提到 0.87。

但是可以看到，相较于基础规则，新学的规则得分会有明显的下降，这可能因为gate审核，或者其他原因，我们目前没有弄的很清楚。

### 第 20 页 · 总结（约 50 秒）

总结一下。

做成的：连接关系由代码负责，所以每张图都能准确读回。L1 把问题减少了大约一半。新的基础 L2 把相似度从 2.46 提到 3.00。而且测试是干净的。

没做成的：问题更少不等于更像书，我们在 ag-740 上看到了这一点。学到的规则没有明显提升，因为全局选择不能靠局部修改来修。【难的电路离书上的图还很远。】

下一步：把学到的规则用在 L1 布局，因为全局选择是在那里做的；用视觉模型学习图的样子；让 L2 看着图片来修改。

### 第 21 页 · 提问（约 10 秒）

我们的汇报就到这里。代码在 GitHub 上。谢谢大家，欢迎提问。

---

## Part 3 · Q&A prep (simple answers / 简单回答准备)

The rubric gives 20 points to Q&A, and 7 of them are for being honest about limits. These are short answers you can use.

1. **Why only 3.02? Did the learned rules fail?**
   They did not hurt, and they help when a local edit can fix the gap (ag-836). But most gaps are global, and L2 only makes local edits. So next we want to use the rules in L1 placement.
   （没有变差；局部能修的地方有帮助；大多数差距是全局的，所以下一步放到 L1 布局里用。）
2. **Can you trust a model as the rater?**
   We kept it clean: a fresh agent, hidden names, shuffled order. It is also stable: same layout, same score, 135 out of 135 times. A human rating study would make it stronger.
   （干净的新 agent、隐藏名字、打乱顺序；相同布局 135 次给分完全一样；以后可以加人工评分。）
3. **How do you make sure the test set did not leak into training?**
   We removed all development circuits and the same circuits in other books, by graph matching. The test set is frozen, kept off GitHub, and its ids are blocked from every prompt. The rule file was frozen before any test drawing.
   （图结构比对去重；测试集冻结、不上 GitHub、编号在提示词里屏蔽；规则文件在测试前冻结。）
4. **Why does the gate refuse good edits, like rotating a resistor?**
   The gate protects connections and readability. If an edit adds crossings or problems, it says no. This keeps the drawing safe, but it also blocks some style changes.
   （gate 保护连接和可读性，加交叉就拒绝；安全但会挡住一些风格修改。）
5. **What is the difference between "code check" and "text only" rules?**
   A code check means our code can measure the rule and fix it. Text only means only a model reading the prompt can use it. 19 rules have a code check, 31 are text only.
   （有代码检查 = 代码能量化和修复；纯文字 = 只有读提示词的模型能用。19 条 vs 31 条。）
