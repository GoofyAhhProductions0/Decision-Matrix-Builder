QFD MATRIX BUILDER - PORTABLE DECISION ENGINE
=============================================

A lightweight Quality Function Deployment (QFD) and weighted trade-study application built using only Python's standard library (tkinter, json, csv). It runs directly from a local folder, shared drive, or USB thumb drive with no extra packages to install. 

Current Tiiny Host website: https://lime-aurore-24.tiiny.site/


1. FOLDER CONTENTS
------------------
Keep all four core files together in the same folder:
- RUNME.bat
The recommended Windows launcher. It finds Python 3 automatically, opens the GUI silently without a black console window, or guides new users to download Python if it is not installed.
- qfd_builder.py
The main application window, GUI layout, keyboard shortcuts, and file saving/exporting.
- qfd_model.py
The scoring engine, Go/No-Go gate checks, +/- 10% margin-of-error analysis, and category weight balance math.
- qfd_widgets.py
The dark theme colors, cell/header status badges, scoreboard cards, and category weight bars.
- _pycache_/ (auto-generated)
Compiled Python cache files created automatically when the program runs. Safe to leave in place or ignore when copying the folder.


2. QUICK START & HOW RUNME.BAT WORKS
------------------------------------
Note: Batch and Markdown files should be inspected with a code IDE (as with anything from the internet) and unblocked to avoid error messaging when trying to run.

To start the program, double-click RUNME.bat.
Requirements:
- Windows PC with Python 3.8 or newer installed (standard installer from https://www.python.org/downloads/ includes tkinter by default).
- No pip installs or internet connection required once Python is installed.
How RUNME.bat works:
1. Sets the working directory to the folder where RUNME.bat is located (cd /d "%~dp0"), so it works reliably even when run from a USB drive.
2. Checks for the Windows Python Launcher (pyw) and launches qfd_builder.py detached so the Command Prompt closes immediately.
3. If pyw is not found, it checks for pythonw.exe (common with Microsoft Store or custom Python installs) and opens the GUI silently.
4. If Python 3 is not installed on the computer, RUNME.bat pauses with a clear message and opens the official Python download page in your browser.


3. HOW TO USE THE MATRIX
------------------------
Scoring and Weighting:
- Weights (WEIGHT):
9 = Critical
7 = High
3 = Moderate
1 = Low
0 = Informational only
Blank / "-" = Unweighted pass/fail gate
- Candidate Ratings:
Weighted rows use: 9 (Strong/Ideal), 7 (Good), 3 (Acceptable), 1 (Weak), or 0 (Unacceptable).
Unweighted rows use: PASS or FAIL.
- Total Score Math:
Each candidate's score is the sum of (Weight x Rating) across all weighted rows.
Maximum possible score is the sum of (Weight x 9) across all weighted rows.
Mandatory Go/No-Go Gating:
- Any row set to GO/NO-GO = YES is a strict pass/fail requirement.
- A candidate fails a gate if its score on that row is 0, FAIL, NO-GO, or left blank.
- Failing even one Go/No-Go gate marks the candidate as DISQUALIFIED on the bottom scoreboard, regardless of its point total.
Margin-of-Error Tolerance (+/- 10%):
- Because weights and ratings involve human judgment, the scoreboard compares eligible candidates against the top score:
Spread % = ((Best Score - Candidate Score) / Best Score) x 100
- Clear Leader (> 10% lead): Highlighted in green on the scoreboard.
- Close Call (<= 10% spread): Highlighted in amber to warn that top candidates are within human error tolerance and deserve closer review.


4. KEY FEATURES & SHORTCUTS
---------------------------
Fast Double-Click Editing in the Table:
- Double-click a Candidate Rating cell: Cycles through 9 -> 7 -> 3 -> 1 -> 0 (for weighted rows) or toggles PASS / FAIL (for unweighted rows).
- Double-click a WEIGHT cell: Cycles through Unweighted -> 9 -> 7 -> 3 -> 1 -> 0 and converts existing ratings automatically.
- Double-click a GO/NO-GO cell: Toggles YES / NO.
- Double-click a Candidate Column Header: Renames that candidate.
Right Sidebar (Inspector & Category Balance):
- Criterion Inspector: Click any row to edit its Category, Criterion Name, Requirement, Weight, Go/No-Go Gate, Ranking Notes, and Option Ratings. Press Enter or click APPLY CHANGES to save edits.
- Category Weight Balance: Shows the total weight share of each category. If any single category holds 45% or more of total matrix weight (when 2 or more categories exist), it is flagged [HIGH] in amber to warn against category bias.
Panel Resizing & Scrolling:
- Drag any divider bar to resize the table, sidebar, or bottom scoreboard. Double-click a divider bar to auto-fit that panel.
- Hold Shift + Mouse Wheel over the table to scroll horizontally across candidates.
- Focus any dropdown in the inspector and scroll the mouse wheel to cycle values.
Keyboard Shortcuts & Buttons:
- Ctrl + N : New blank matrix
- Ctrl + O : Open a saved .qfd.json file
- Ctrl + S : Save current matrix to .qfd.json
- FILE -> LOAD SAMPLE ENGINEERING MATRIX : Reloads the built-in trade study example
- EXPORT CSV : Exports the matrix, totals, Go/No-Go statuses, +/- 10% confidence notes, and category weights to an Excel-ready .csv file


5. HELPFUL REMARKS
------------------------------------
- Native Save Files (.qfd.json): Always save a .qfd.json copy when working on a study so you can reopen and edit it later. CSV files are for reporting in Excel and cannot be re-imported.
- Customizing Defaults:
To change the built-in sample matrix, edit DEFAULT_DATA at the top of qfd_model.py.
To change the +/- 10% close-call threshold or colors, edit threshold_pct or the color codes at the top of qfd_widgets.py.
