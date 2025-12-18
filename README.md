# VibeKill

> Vibe coding is an AI-driven software development approach where developers describe desired functionality in natural language (like a "vibe" or feeling), and a Large Language Model (LLM) generates the code, with the human guiding and refining it through iterative prompts rather than writing most of the code manually

So I've been trying this lately and it's a bit of fun. Problem is that the code inevitably becomes spaghetti unless you really invest the time in reviewing it after each edit. By asking the AI to clean itself up, you just add more layers of abstraction and complexity to the codebase. What you're left with is a big ball of mud that works 😄, but is hard to maintain 😅. For this reason, you absolutely **cannot** develop complex multi-state programs in this way. I'm not saying that as in, "you're not allowed"; I mean to say that the tech isn't quite there yet. You've got a context window with the AI that is good for ~100 prompts; but the more you ask it, and the larger the codebase grows, eventually a 'tipping point' is reached with this context window, and the agent becomes so inefficient that you'd be more productive just writing the code yourself. Issue is that once you've reached this point, it's already too late- you *can't* manually add to the codebase anymore because it's spaghetti.

🔥🔥🔥 **That's where *VibeKill* comes in.** 🔥🔥🔥

VibeKill is a tool that helps you manage your vibe coding projects by allowing you to "kill the vibe":
1. Scan over the content of your project
2. Generate a comprehensive set of all the import modules, methods, classes, functions and variables used.
3. Check for unused, minimally used, or redundant code.
4. Output a report in Markdown format that you can use to refactor your codebase.

## Usage

> Note: VibeKill is **non-destructive**; it does not modify your codebase, only analyses it and generates a report.

Copy `VibeKill.py` into the root folder of your project, then run:

```shell
python VibeKill.py
```
This will generate a `VibeKill_Report.md` file in the same directory, containing the analysis of your codebase.

**Files matching `.gitignore` patterns are completely excluded from analysis (not scanned at all).**
- `__init__.py` files are excluded from the "Unused Files/Modules" section since they are package markers, not standalone modules.
- Variables assigned from other unused variables are also marked as unused.
- Classes and functions only defined within unused classes or functions are also marked as unused.

I recommend cloning this repo, and running VibeKill in its *own* directory. `VibeKill.py` itself should be clean of any unused code, but `example.py` and the files in `more_examples/` are intentionally left with unused code for testing purposes.

#### Acting on the Report

Once you have the `VibeKill_Report.md`, you can review the unused code sections. For each unused item, consider:
- Validating that *files* are safe to delete is the quickest way to remove swaths of unused code. Move them to a backup location outside your project directory first, then run your tests to ensure nothing breaks. Re-run VibeKill do get a clean report.
- Anything like `MyClass` or `my_function`? *Search* the entire codebase for the unused keyword to ensure it's truly unused. You should only see it in the definition (and probably in the report itself now too 🙊). BUT: *VibeKill* should *also* detect when the only references to a variable are from other unused variables, and mark them as unused too. So you may uncover entire *chains* of unused code.
- If you're ever in doubt about whether something is truly unused, comment it out first, then run your tests. If nothing breaks, it's safe to delete.

## ⚠️ Danger Notes ⚠️

Please note that this is not a linter, or a data flow analyzer. The purpose of VibeKill is to help you mass-delete AI slop from projects you don't care too much about (If you *did* care, you wouldn't have 'vibe coded' it... right?). It is not intended to be used on production codebases without careful review.

It uses static code analysis to determine usage, and as such, there are some edge cases where it may produce false positives (i.e., mark something as unused when it is actually used).

- **Class properties and method-level variables are NOT analyzed for usage.** Only module-level variables are analyzed. So if you have a class with properties that are never used, they will *not* be reported as unused. This is for safety, as removing class properties or method-level variables can easily break code if they are used in ways that are not easily detectable (e.g., via reflection, dynamic attribute access, etc.).
- Files, functions or classes in your python code that are called in a language *other than Python* (e.g., shell, JavaScript, etc.) may be marked as falsely-unused.
- If your project is intended to be called in the command line (e.g., `python -m mymodule`), the module may be marked as unused.
- Dynamic imports (e.g., using `importlib` or `__import__`) may lead to false positives.
- If your project uses reflection or metaprogramming techniques to access attributes dynamically, some attributes may be marked as unused.  Basic usage (e.g., `getattr(obj, 'attribute_name')`) is supported, but more complex patterns may not be detected.
- Sometimes, classes may have methods defined that are not called directly, but throw type checker warnings if removed. These methods may be marked as unused.
- I am sure there are a billion+ other edge cases I haven't thought of.

## Requirements
- Python 3.6+

## FAQ

**Yes**, this is in itself, largely vibe coded.

**Yes** I ran VibeKill on its own codebase, and it reported unused code *in-itself*. I deleted the superflous `import os` and `import sys` statements that LLMs love to add to everything, and re-ran it; now it's clean 🫡.