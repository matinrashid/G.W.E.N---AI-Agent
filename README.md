G.W.E.N
A local AI assistant that runs on my own Mac. It uses Qwen3.5 9B through Ollama, so nothing is sent over the internet. I built it to learn how AI applications are made, and above all how to test them. The evaluation scripts are as much a part of the project as the chat.


What it does
You chat with it in a browser, and the answer streams in as the model generates it. The model remembers nothing between requests, so the Flask backend keeps the conversation in a list and sends the whole history every time.

G.W.E.N also has two tools, list_files and read_file, that let it read text files from one folder on the computer. It cannot write, change or delete anything.

The side panels in the interface show real measurements: Ollama status, response time, time to first token and tokens per second. The orb and the waveform are only animation. They show whether it is waiting, thinking or answering.
How it fits together
Browser (static/index.html)
   |  POST /chat, answer streamed back line by line
Flask backend (app.py)
   |  system prompt (prompts.py) + conversation history + tool list
Ollama on localhost:11434
   |
Qwen3.5 9B

If the model asks for a tool, app.py runs it through tools.py and sends the result back to the model. This repeats at most four times per question, then the tools are taken away so the model has to answer in text.
Running it
You need Python 3.12, Ollama and enough memory for a 9B model. I use a MacBook with an Apple M4 and 16 GB. The model is about 6.6 GB.

From the project folder:

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
ollama pull qwen3.5:9b
python app.py

Then open http://127.0.0.1:8000. Ollama has to be running.

To try the file tools, create the folder they are allowed to read and put a text file in it:

mkdir -p ~/gwen-files
echo "Meeting on Thursday at 14:00." > ~/gwen-files/notes.txt

Only put files there that you are fine with a model reading.
Project layout
app.py              Flask backend: streaming and the tool loop
prompts.py          system prompt, in several versions
tools.py            read-only file tools and their safety rules
static/index.html   the interface
tests/              unit tests for the file tools
evaluation/         test cases and scripts for evaluating the model
requirements.txt
The file tools
The rules are enforced in tools.py:

Only one folder, ~/gwen-files, can be read.
Paths are resolved before they are checked, so ../ and symlinks cannot lead outside the folder.
Hidden files such as .env are blocked.
Only .txt, .md, .csv and .json files, and nothing over 100 KB.
No tool writes or deletes.
Every tool call is logged to the terminal.

There are 12 unit tests for this, and pytest runs them. The system prompt also tells the model to treat text inside files as data and not as instructions, but I don't rely on that. The limits are in code, so they hold even if the model is fooled.
Evaluation
A language model can give different answers to the same question, so one run proves little. evaluation/cases.json holds about 20 test questions in seven categories: facts, math, typos, hallucination, language, what it can do, and identity. run_eval.py asks each question several times and counts how many answers pass.

Most checks are simple: does the answer contain an expected word, and is it in the right language (a word-count heuristic). Some things word matching cannot judge, such as whether the model made up a capital for a country that does not exist. For those, a second model call (judge.py) grades the answer against a written criterion. To see whether that judge can be trusted, calibrate_judge.py compares its verdicts with answers I labelled by hand.

The system prompt exists in several versions in prompts.py, so I can change one rule and measure the effect.

python evaluation/run_eval.py v2 10         # prompt version v2, each question 10 times
python evaluation/show_case.py v2 lang-sv-name   # read every answer for one test case
python evaluation/calibrate_judge.py        # compare the judge with my own labels
What I found
Language. When I switched from Swedish to English in the middle of a conversation, G.W.E.N often kept answering in Swedish. With the first prompt it answered in the right language 2 times out of 30. After I rewrote the rule it was 16 out of 30. A later prompt version scored 26 out of 30 once and 5 out of 10 on the next run, so I treat differences of a few answers as noise and trust only large ones.

Hallucination. My first version of this check used a word list, and it failed about a third of the answers. Reading them showed that most were fine and the list was too narrow. Replacing it with the judge fixed that. The calibration then found one case where the judge let through a guess that was phrased with a reservation, and sharpening the criterion fixed it.

File tools. When I first connected them, the model made up what a file contained instead of reading it. After I told it not to guess and removed an example file name from the tool description, its answers matched the real files. I changed several things at once, so I don't know which one fixed it.
Limits
This is a learning project. The test set is small, and the judge was checked on only 19 answers, some of which I wrote by hand to contain mistakes. The judge is also the same model that writes the answers, which can make it lenient toward its own style.

There is no login. The server listens on 127.0.0.1 only and should not be exposed to a network. All browser tabs share one conversation. Tool results are not kept in the history, so if you ask about a file again later, the model has to read it again.
Not done yet
Measuring tool use and prompt injection systematically, long-term memory, and a native macOS app.
