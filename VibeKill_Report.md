# VibeKill Analysis Report

**Project:** `VibeKill`  
**Files Analyzed:** 4  
**Total Imports:** 12  
**Total Functions:** 35  
**Total Classes:** 7  
**Total Variables:** 11  

## 📊 Summary

- **Unused Files:** 2
- **Unused Imports:** 2
- **Unused Classes:** 2
- **Unused Functions:** 2
- **Unused Variables:** 6

## 📄 Unused Files/Modules

These Python files are never imported anywhere in the codebase:

- **example.py** (module: `example`)
- **more_examples\someModule.py** (module: `more_examples.someModule`)

## 🔴 Unused Imports

These imports are not referenced anywhere in the codebase:

- `os` in **example.py** (line 4)
- `from sys import path` in **example.py** (line 5)

## 🟠 Unused Classes

These classes are defined but never instantiated or referenced:

- `useless_class` in **example.py** (line 66)
- `totally_dead` in **example.py** (line 73)

## 🟡 Unused Functions

These functions are defined but never called:

- `dead_method()` in **example.py** (line 36) (in used_class)
- `dead_helper_function()` in **example.py** (line 59)

## 🔵 Unused Module-Level Variables

These module-level variables are assigned but never used:

- `unused_variable` in **example.py** (line 11)
- `no_real_purpose` in **example.py** (line 14)
- `dead_variable` in **example.py** (line 15)
- `dead_var` in **example.py** (line 20)
- `im_dead` in **example.py** (line 93)
- `i_do_nothing` in **more_examples\someModule.py** (line 1)

## ✅ Most Referenced

Top 10 most-used names in your codebase:

- `self`: 469 references
- `node`: 151 references
- `report`: 124 references
- `ast`: 83 references
- `append`: 76 references
- `name`: 66 references
- `report.append`: 41 references
- `analyzer`: 32 references
- `alias`: 30 references
- `annotation`: 26 references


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
