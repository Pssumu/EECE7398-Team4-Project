<!-- Converted from Meeting_Notes.docx; the .docx is the original. -->

# Project Guidance Meeting: Netlist-to-Schematic Generation (Topic 2)

*Cleaned-up notes from the discussion between the professor and Team 4. Filler words, repetition, and garbled speech-to-text fragments have been removed.*

## 1. Key Resources

The professor stressed that we should stay up to date with the latest available resources. Recent work in this area usually comes as papers, sometimes with code open-sourced on GitHub.

### 1.1 Analog Canvas (dataset / website)

- Website: https://analog-canvas.tokenzhang.com/g/4aaa83fcz8

- Listed in the topic description. It is a free website; you only need to sign up and log in.

- After logging in, you can access all of its designs. Each design includes the schematic, the netlist, and possibly some text labels.

- As far as the professor knows, it is one of the largest such collections and is fairly well maintained. It has everything we need for training or evaluation.

- It gives us roughly 5,000–8,000 ready-to-use netlist/schematic pairs. Otherwise we would have to crop images and label them ourselves.

### 1.2 Schemato (recent arXiv paper)

- Schemato, a paper recently released on arXiv, does, to some extent, exactly what this project proposes. It describes its method.

- During the meeting, the team checked: the authors released their dataset but apparently not their code.

- This paper and the dataset above are the most important resources to review first.

## 2. How to Use Existing Work

- Don't simply take what a published paper has already done and present it as our own work. Stand on the shoulders of giants: find aspects we can improve or do better.

- A reasonable first step is to follow the paper's description and try to reproduce what they achieved. Since the code isn't released, the description should still give a good sense of their approach.

- Read it with a grain of salt. Their method is not necessarily the best or the only way. Think critically about whether each choice is right and whether alternatives exist.

- Even with the existing methods and datasets, identify the remaining gaps we could address. This is a very important part of the project.

- The purpose of the project is not just to recreate what others have done.

## 3. Data and Evaluation

- Recall the validation set vs. test set from the first lecture.

- With this much data, we can likely train something that performs very well on the existing dataset. That alone is not enough.

- **Build our own test set:** manually collect some netlists from other sources that the model has never seen. Holding out part of the existing dataset is not sufficient. Then check whether we still get reasonable performance.

- The team asked whether this should be done, since it was raised in the revised proposal. The professor confirmed: yes, it should.

## 4. Two Levels of the Task and How to Measure Them

- **Level 1, readability:** the schematic should be clean and readable, without messy or crossing connections.

- **Level 2, style matching:** the drawing should match the style of figures found in papers and textbooks.

- Ideally, the project achieves both. At this stage we should also build a comparison test set for textbook-style and paper-style figures.

- Topic 2 is very visual, so it is easy to see what goes wrong or whether the style matches.

- However, we can't present a hundred images. Show a few example images as clear evidence of improvement, and also define numerical metrics to measure (a) how close we are to a target style and (b) how readable/clean the design is. The team agreed to define these metrics.

## 5. Project Status and Time Management

- The team said they have not started yet. They planned to wrap up the proposal discussion and then set a timeline for the next week. Some background (e.g., circuit definitions) still needs to be learned.

- The professor noted that this year's schedule leaves much more time for the project than in past years, when it was usually about two weeks.

- Manage time well: discuss as a group, but assign clear individual tasks so members can work in parallel instead of waiting on each other. Set some regular sync points.

## 6. Using LLMs: API vs. Local Models

- The team asked whether LLMs should be downloaded to run locally or used through an API.

- The professor recommended starting with an API (or cloud accounts available to each student). Local deployment is only possible with open-weight models, which tend to perform worse.

- Optimizing or switching approaches later is fine. The API is a good starting point.

## 7. Methodology: Classic Algorithms + Agent

- Don't rely entirely on an agent. First map out the problem in terms of methods (this is a suggestion; the professor hasn't studied the problem in depth).

- For example, device placement (Level 1) has many classic algorithms that account for connectivity. Many are rule-based or use an analytical cost function. Don't dismiss these classic methods.

- When using an agentic approach, incorporate these classic methods. That usually gives the best results.

- The team's updated plan: in the first proposal, the idea was to let the agent solve the problem by itself. Now the team will implement the proper algorithms (placement, routing, etc.) as tools. The agent will decide when to call each tool, how to call it, and which parameters to pass. The professor agreed this is the right way to think about it.

---

# 项目指导会议纪要：网表到原理图生成（主题二）

*本文为教授与 Team 4 讨论内容的整理版，已删除口头语、重复内容及语音转写中的错误片段。*

## 1. 关键资源

教授强调，要及时跟进该领域最新的可用资源。这类工作通常以论文形式发布，有时也会在 GitHub 上开源代码。

### 1.1 Analog Canvas（数据集 / 网站）

- 网站：https://analog-canvas.tokenzhang.com/g/4aaa83fcz8

- 已列在课题描述中。该网站免费，只需注册登录即可使用。

- 登录后可以访问其全部设计。每个设计都包含原理图、网表，可能还附带一些文本标签。

- 据教授所知，这是目前规模最大的同类资源之一，维护得也比较好，训练和评估所需的信息基本齐全。

- 这样我们直接就有大约 5,000–8,000 组现成的网表/原理图数据，不必自己裁剪图像、手动打标签。

### 1.2 Schemato（近期 arXiv 论文）

- 最近 arXiv 上发布的论文 Schemato，在某种程度上做的正是本项目要做的事，论文中描述了他们的方法。

- 会上团队当场查了一下：作者公开了数据集，但似乎没有开源代码。

- 这篇论文和上面的数据集是最需要优先研读的资源。

## 2. 如何对待已有工作

- 不要把已发表论文中已经做完的内容直接拿来，当作我们自己的工作。要站在巨人的肩膀上，找出可以改进、可以做得更好的地方。

- 第一步可以按照论文的描述，尝试复现他们的结果。虽然没有开源代码，但根据描述应该能大致理解他们的做法。

- 要带着审慎的态度阅读。他们的方法未必是最好的，也未必是唯一的。要批判性地思考每个选择是否合理、是否有替代方案。

- 即便已有现成的方法和数据集，也要找出其中仍未解决、我们可以弥补的空白，这是项目非常重要的一部分。

- 本项目的目的不只是复现别人已经做过的工作。

## 3. 数据与评估

- 回顾第一节课讲过的验证集与测试集。

- 数据这么多，我们很可能可以训练出在现有数据集上表现很好的模型，但这还不够。

- **构建自己的测试集：**从其他来源手动收集一些模型从未见过的网表。仅从现有数据集中留出一部分是不够的。然后看看在这些数据上是否仍能取得合理的效果。

- 团队问到修订版提案中提出的这一点是否应该做，教授确认：应该做。

## 4. 任务的两个层级及评估方式

- **层级一，可读性：**原理图要整洁、易读，连线不要杂乱交叉。

- **层级二，风格匹配：**绘图风格要与论文和教科书中常见的插图一致。

- 理想情况下两者都要做到。现阶段还应构建一个用于对比的测试集，涵盖教科书风格和论文风格。

- 主题二的好处是结果非常直观，生成后很容易看出哪里有问题、风格是否匹配。

- 但汇报时不可能展示上百张图。应展示一些示例图作为改进的直观证据，同时设计数值指标，衡量 (a) 与目标风格的接近程度，以及 (b) 设计的可读性/整洁程度。团队同意会定义这些指标。

## 5. 项目进展与时间管理

- 团队表示目前还没有开始。计划先把提案相关的讨论收尾，再制定下周的时间表。部分背景知识（如电路相关定义）还需要学习。

- 教授提到，今年的课程安排给项目留出的时间比往年多得多，往年通常只有两周左右。

- 要做好时间管理：小组共同讨论，但要明确分配个人任务，让大家能并行推进，而不是互相等待。同时设定定期的同步节点。

## 6. 大语言模型的使用：API 还是本地部署

- 团队询问是应该把大语言模型下载到本地运行，还是通过 API 调用。

- 教授建议先从 API（或每位学生可用的云账号）开始。只有开源权重模型才能本地部署，而这类模型性能往往较差。

- 之后如果想优化或尝试其他方案也可以，但 API 是一个不错的起点。

## 7. 方法论：经典算法 + 智能体

- 不要完全依赖智能体。先从方法层面把问题梳理清楚（教授说明这只是建议，他尚未深入研究该问题）。

- 例如，器件布局（层级一）已有许多考虑连接关系的经典算法，很多是基于规则的，或者可以定义解析式的代价函数。不要忽视这些经典方法。

- 使用智能体方法时，应把这些经典方法融入进来，这样通常效果最好。

- 团队更新后的思路：最初提案中设想让智能体自己去解决问题；现在改为先实现正确的算法（布局、布线等）作为工具，由智能体决定何时调用、如何调用以及传入什么参数。教授认可这是正确的思路。
