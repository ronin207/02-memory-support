Extractor | Graphiti eligible | remains del A | del B | Mem0 shared lost del A | Cognee shared lost | order test, A first (Mem0 study sentence)
Gemma 3 4B | -- | -- | -- | 1/38 | 0/78 | 30/40
Ministral 3 8B | 20/80 | 6/10 | 6/10 | 0/36 | -- (only 20 of 80 events run) | 16/40
Gemma 3 12B | 80/80 | 15/40 | 17/40 | 4/39 | 0/80 | 37/40
gpt-oss 20B | -- | -- | -- | 6/29 | 0/80 | 40/40
Gemma 3 27B | 76/80 | 25/38 | 21/38 | 1/39 | 0/68 | 16/40
Qwen3 32B | 74/80 | 23/37 | 21/37 | 0/40 | 0/80 | 34/40
gpt-oss 120B | -- | -- | -- | 3/25 | 0/80 | 40/40
Qwen3 235B | 78/80 | 18/39 | 22/39 | 0/20 | 0/80 | 16/40
Mistral Large 3 | 80/80 | 17/40 | 18/40 | 0/38 | 0/80 | 33/39
DeepSeek V3.2 | 78/80 | 22/39 | 17/39 | 0/40 | 0/80 | 39/40
GLM-5 | 80/80 | 10/40 | 8/40 | 1/37 | 0/80 | 39/40
Kimi K2.5 | 72/80 | 21/36 | 17/36 | 1/40 | 0/80 | 39/40

lowest order-test loss: 16 | highest Mem0 screening loss: 6 | Graphiti eligible range on the eight complete runs: [72, 74, 76, 78, 78, 80, 80, 80]

LaTeX rows (Graphiti | Mem0 | Cognee: eligible, remains, lost):
    Gemma 3 4B      & --  & --  & --  & 76  & 13  & 1  & 78  & 0   & 0  \\
    Ministral 3 8B  & 20  & 12  & 0  & 72  & 2   & 1  & --  & --  & --  \\
    Gemma 3 12B     & 80  & 32  & 0  & 78  & 0   & 4  & 80  & 0   & 0  \\
    gpt-oss 20B     & --  & --  & --  & 58  & 0   & 6  & 80  & 0   & 0  \\
    Gemma 3 27B     & 76  & 46  & 0  & 78  & 1   & 1  & 68  & 1   & 0  \\
    Qwen3 32B       & 74  & 44  & 0  & 80  & 0   & 0  & 80  & 0   & 0  \\
    gpt-oss 120B    & --  & --  & --  & 50  & 0   & 5  & 80  & 1   & 0  \\
    Qwen3 235B      & 78  & 40  & 0  & 40  & 0   & 1  & 80  & 0   & 0  \\
    Mistral Large 3 & 80  & 35  & 0  & 76  & 0   & 0  & 80  & 0   & 0  \\
    DeepSeek V3.2   & 78  & 39  & 0  & 80  & 0   & 0  & 80  & 1   & 0  \\
    GLM-5           & 80  & 18  & 0  & 74  & 0   & 1  & 80  & 0   & 0  \\
    Kimi K2.5       & 72  & 38  & 0  & 80  & 0   & 1  & 80  & 1   & 0  \\
