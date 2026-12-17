# Counter User Guide

Counter helps you classify cells while you look down the microscope. You press one key for each cell, and Counter keeps the count for each category, works out the totals and percentages you ask for, and tells you when you reach your target. Each set of counts is saved as one row, called a record.

You can choose your own keys, your own columns and what is recorded about each count. A set of keys, columns, metadata fields and a target is called a **profile**. Counter comes with three example profiles, and it starts with the **Left hand** profile. The keys in this guide are the Left hand keys; other profiles differ (see "Profiles" below).

## Starting Counter

How you start Counter depends on how it was installed:

- **Installed on this computer:** click **Counter** in the Start menu, on the desktop, or on the taskbar if you pinned it there.
- **On a USB drive:** open Counter's folder on the drive and double-click `Counter.exe`.
- **From source:** open a command prompt in the source folder and type `RunCounter.bat`, then press Enter.

To install Counter, or pin it to the taskbar, see the install instructions: `Install.html` in Counter's folder, or `counter/docs/Install.md` in the source.

A small **Starting…** window shows while Counter loads. The first start after installing takes the longest. Then the Counter window opens with an empty record, ready to count.

Counter draws its window with Microsoft Edge WebView2, which nearly every Windows computer has. On a computer without it, Counter says so before its window opens, and offers to open Microsoft's WebView2 page, where you can install it (see the install instructions).

Only one Counter runs at a time. If you start it again while it is open, the open window comes to the front instead, so two copies can never write over each other's work.

## The Counter window

The window has a toolbar and two tabs:

- **The toolbar** at the top has the file buttons (New, Open, Save, Save As, Upload to LIMS), the name of the open file and its format (**Excel**, **CSV** or **CSV, protected**), the profile list, the Sound button, the Help button, and the counting mode.
- **The Counting tab** is where you count. It has the current record and the records table.
- **The Keys and profiles tab** is where you choose and change keys (see "Changing keys" below). Counting is paused while it is open.

On the Counting tab:

- **The Session bar** at the top shows the operator and the profile's session and file fields (see "Sessions and the operator" below).
- **The current record** is the record you are counting now. It shows its record fields (AnimalID and Run # in the example profiles), the Target and the Timestamp, the command buttons, one tile for each counting column, the value of each calculated column (Total and Pct Normal in the example profiles), and a progress bar toward the target.
- **The records table** at the bottom lists every record. The current record is the last row, outlined in blue and in bold. Rows above it are finished records. Its first two columns, SessionID and RecordID, start narrow and grey; point at a cell to see all of it, or widen the column (see "The records table" below). Columns that have a colour (see "Column colours" below) are shown in it.

Each button shows its key, if the profile gives it one. Every command has a button, so you can always use the mouse.

You can make the window larger or smaller. When the window is small, the buttons and tiles move onto more lines and the table scrolls. With many counting columns the tiles get smaller, and the tile area scrolls if they don't all fit.

### The records table

- **Resizing a column:** drag the border on the right of a column's header. Double-click the border to fit the column to its contents. Counter remembers the widths for each profile, so they are the same the next time. Columns are resized with the mouse only.
- **Going through the records from the keyboard:** while counting is paused (press **Esc**), the arrow keys move a blue outline over the finished records' cells, and **Enter** or **F2** opens the correction form for that cell (see "Correcting a finished record" below). Counting keys never move the outline. Resuming counting removes it.

### Dropping a file onto the window

You can drag a CSV file, an Excel workbook or a metadata file from File Explorer and drop it onto Counter: it opens as if you had chosen it with **Open**, with the same checks and questions. Counter ignores anything else you drop.

## Counting

Press a counting key once for each cell you see. In the Left hand profile, each category has this key:

- **A**: Normal
- **S**: Free Head
- **D**: Abnormal Head
- **F**: DMR
- **T**: Proximal
- **G**: Distal
- **V**: Tail Defect
- **E**: Midpiece Defect
- **R**: Tail Coil

Each category's key is also shown on its tile, so you can check it on screen. If you change the keys or the profile, the tiles change with them.

Some things to know about the keys:

- **Shift and Caps Lock don't matter.** A counting key counts the same whether letters are capitals or not.
- **Holding a key down counts once.** To count two cells, press the key twice.
- **Every count gives feedback.** The tile flashes and a short beep sounds. While Counter is saving a large file, the count shows in its tile at once, faded, and is confirmed when the save ends; the save chip in the toolbar says **Saving… keep counting**. No count is lost.
- **Counts always go to the current record.** Clicking a row in the table doesn't change where counts go, and finished records can't be changed.

In the example profiles, Counter adds up the **Total** of all categories as you count, and **Pct Normal** is Normal divided by Total, times 100, to 2 decimal places. It shows `—` until you count something. These are calculated columns: you can change them and add your own (see "Columns" below). Every calculated column is worked out again after each count, undo, redo and clear.

## Counting mode: pausing and resuming

The counting mode is shown at the top right of the window. It is always in one of three modes:

- **Counting** (green): counting keys count, wherever you last clicked.
- **Paused** (amber): counting keys do nothing. If you press one, the mode box shakes to remind you that counting is paused.
- **Paused while typing** (amber): you are typing in a box, such as AnimalID, the operator or Target, so letters go into the box instead of counting.

To pause or resume, press **Esc** or click **Pause** (the button then reads **Resume**). You can always pause and resume with the mouse, whatever keys your profile uses.

Counting is also paused while a message is open, while the profile list is open, while the user guide or the Quick start is open, and while the Keys and profiles tab is open. The mode box says why. Clicking **Resume** on the Keys and profiles tab takes you back to the Counting tab.

When you finish typing in a box, press **Enter** to keep what you typed or **Esc** to cancel it. Counter then goes back to the mode it was in before.

## Undo and redo

If you press the wrong key, you can take the count back:

- **Undo** (**Ctrl+Z**, or the Undo button) takes back the last count. Press it again to take back the count before that.
- **Redo** (**Ctrl+Shift+Z**, or the Redo button) puts back a count you just undid.

Undo and redo work only in the current record. Once a record is finished, or its counts are cleared, its counts can't be undone.

## Finishing a record

When you have finished counting a sample, press **Ctrl+Space** or click **Finish record**. The record moves into the table, and a new, empty current record starts:

- with the same AnimalID
- with the next Run #
- with a new Timestamp and the next RecordID

A record with no counts can't be finished. A record whose required fields are empty can't be finished either: Counter names the field to fill in (see "Metadata fields" below). If you press Ctrl+Space before counting anything, Counter tells you that nothing has been counted yet.

## Clearing the counts

To start the current record over, press **Ctrl+Shift+Backspace** or click **Clear counts**. Counter asks first:

- **Clear** sets every count in the current record back to zero. The AnimalID, Run #, Timestamp and the other fields stay the same.
- **Cancel** (or Esc) leaves the counts as they are.

Finished records are never cleared.

## AnimalID and Run #

The AnimalID identifies the animal the sample comes from. Run # numbers the records for that animal: 1, 2, 3 and so on. In the example profiles they are metadata fields (see "Metadata fields" below): AnimalID is typed in and carried over, and Run # counts up and goes back to 1 when AnimalID changes.

To set the AnimalID, click the AnimalID box, type the ID, and press **Enter**.

- **A new AnimalID starts a new record.** If the current record already has counts, Counter finishes it and starts a new record with the new AnimalID and Run # 1. A message tells you this happened.
- If the current record has no counts yet, it simply takes the new AnimalID, and Run # goes back to 1.
- Typing the same AnimalID again changes nothing.
- When you finish a record, the next record keeps the same AnimalID and its Run # goes up by 1.

You can change the AnimalID only on the current record. Finished records keep the AnimalID they had, unless you correct it by hand (see "Correcting a finished record" below).

## Metadata fields

Metadata fields record what you know about each count: the slide, the stain, the lab, the room. A profile lists its fields, in order. Each field has:

- **a name**, which follows the same rules as column names (see "Counting columns" below). It can't be SessionID, RecordID, Timestamp or Target.
- **a type**: **Text**, **Whole number** (like 12), **Decimal number** (like 2.5), **Date and time** (like 2026-11-02 14:30; a date alone is fine too, and Counter writes it as 2026-11-02 00:00:00), or **Choice from a list** that the field defines.
- **a level**:
  - **Record**: a column in the file, with one value per record, entered in the current record.
  - **Session**: one value per session (see "Sessions and the operator" below), kept in the metadata file.
  - **File**: one value for the whole file, kept in the metadata file.
- **how it is filled**:
  - **Typed in**: you type it. Each new record, session or file starts from the field's default.
  - **Typed in, carried over to the next one**: you type it, and the next record, session or file keeps the value. Session and file values carried over are also kept when you close Counter, for each profile, and come back the next time.
  - **Counting up by 1 with each record**: 1, 2, 3 and so on, back to 1 when a chosen record field changes. Run # is one of these.
  - **Stamped with the date and time** when the record starts.

  Only record fields can count up or be stamped.
- **Required**, if you tick it. You can always count, but while a required field is empty the record can't be finished: Counter names the field to fill in, and your counts stay in the current record. Its box has a red dashed outline and a red `*`.
- **a default**, which fills it when a new record, session or file starts.

A value of the wrong type is refused when you enter it, with a message saying what's expected, for example "Weight must be a number, like 2.5". Extra spaces and hidden characters are removed, as in every other box. Numbers are written to the file as numbers.

### Entering values

Each field has its own box in the main window. Record fields are in the current record, next to Target. Session and file fields are in the Session bar above it, after the operator. A field that counts up or is stamped only shows its value. A choice field is a list to pick from.

Typing in a box pauses counting. Press **Enter** to keep what you typed or **Esc** to cancel it.

- **A record field** changes only the current record. If other fields count up and go back to 1 when this field changes (as Run # does with AnimalID), changing it finishes a record that has counts, as a new AnimalID does.
- **A session field** starts a new session (see below).
- **A file field** changes the value for the whole file, at once. It doesn't start a new session.

### Changing the fields

Fields are on the **Keys and profiles** tab, under **Metadata fields**. The example profiles can't be changed: copy one first.

- **Add field…** opens a form: the name, the level, how it is filled, the type, the choices (one per line) for a choice field, the field that sends a count-up field back to 1, whether it is required, and the default.
- **Edit…** opens the same form for an existing field, without the name. To change the name, use **Rename…**.
- **↑** and **↓** change the order. Record fields are the first columns of the file after Counter's own, in this order.
- **Remove…** removes the field from the profile, after asking. Count-up fields that went back to 1 when it changed no longer do.

With a file open, record fields follow the rules for columns (see "What happens to a file when columns change" below): a new record field is added as an empty column, a removed one stays in the file greyed out, **Rename…** renames the column after asking, and moving one rewrites the file. Changing a field's level to or from **Record** asks first. Session and file fields aren't columns: their values stay in the metadata file.

## Sessions and the operator

A **session** is one stretch of counting into one file, by one operator, with one profile and one set of session values. Every record says which session it was counted in.

A new session starts when:

- you start a new file (New), or open one
- you switch profile
- you change the operator, or any session field

A session ends when you close the file (by New, Open or closing the window) or when the next one starts. A long pause doesn't end a session.

**The operator** is the person counting. Type your name in the **Operator** box in the Session bar and press **Enter**. Counter records it for every session and remembers it the next time it starts. The operator can be empty.

**Changes wait for a record boundary.** A record can't be split across two sessions. If you switch profile, change the operator or change a session field while the current record has counts, Counter asks **Finish the record first?**:

- **Finish the record and change** finishes the record, then makes the change.
- **Cancel** changes nothing.

If the record can't be finished because a required field is empty, Counter names the field and changes nothing. Record fields, such as AnimalID, can still change in the middle of a record.

### SessionID and RecordID

Counter adds two columns at the start of every file:

- **SessionID**: the session's start time and four random characters, for example `20261102-143205-7F3A`. It sorts by time, and it stays unique when files from different computers are put together.
- **RecordID**: the SessionID and the record's number in that session, for example `20261102-143205-7F3A-0007`. It identifies a record even after you sort the rows in Excel.

Counter fills them in itself. No column or field of yours can have these names.

## The target

The target is the number of cells you want to count in each record. Each profile has its own target; in the example profiles it is 100.

To change it, click the Target box, type a whole number of 1 or more, and press **Enter**. If you type anything else, Counter puts the old target back and tells you why.

- The new target applies to the current record and every record after it. Finished records keep the target they had.
- The new target is saved in the profile you are counting with, so it is still there next time.
- An example profile, or a profile whose settings were issued by your lab (see "Read-only sections" below), can't be changed. There the new target lasts until you switch profile or close Counter, and Counter tells you how to keep it: make a personal copy.
- The target is saved with each record.
- The progress bar and the text next to it (for example "64 of 100") show how close you are.

The target is compared against one column of the profile, its **target column**. In the example profiles it is Total, so the target is a number of cells. The progress text names the column, for example "Total 64 of 100". To compare against another column, see "The target column" below.

When the target column first reaches the target:

- a two-tone alert sounds, once
- the progress bar turns green
- a **Target reached** badge appears
- the current-record panel flashes

The alert doesn't sound again for the same record, even if you undo and count again. If you raise the target above the target column's current value, the alert sounds again when you reach the new target.

### Lowering the target below the Total

If you type a target that is at or below the current record's Total (or whichever column is the target column), what happens depends on whether there are finished records:

- **No finished records yet:** the new target is used straight away. The record is marked as reached, without the alert.
- **There are finished records:** Counter asks what you want:
  - **New records only** (the usual choice): the record you are counting keeps its old target, and the next record uses the new one. Finished records don't change.
  - **This record too**: the record you are counting takes the new target as well. It is marked as reached and the alert sounds, unless the record had already reached its target.
  - **Cancel** keeps the old target.

The Target box always shows the target for new records. The text next to the progress bar shows the target of the record you are counting. If you chose **New records only** and then want this record to use the new target too, type the same target again and press **Enter**: Counter asks again.

## Profiles

A profile is a name, its columns (see "Columns" below), a set of keys (the counting keys and the command keys) and a target. Counter comes with three example profiles. They all have the same nine counting columns, Total and Pct Normal:

- **Left hand**: counting keys on the left half of the keyboard, commands as chords with Ctrl. This is the profile Counter starts with, and its keys are the ones in this guide.
- **Right hand**: the mirror of Left hand. Counting keys on the right half, commands as single keys or chords with Right Ctrl.
- **Two-handed**: counting keys on the left, commands as single keys on the right, for a desk where you don't hold the microscope while you count.

The example profiles side by side:

| What it does | Left hand | Right hand | Two-handed |
|---|---|---|---|
| Normal, Free Head, Abnormal Head, DMR | A, S, D, F | J, K, L, ; | A, S, D, F |
| Proximal, Distal | T, G | Y, H | T, G |
| Tail Defect, Midpiece Defect, Tail Coil | V, E, R | M, I, U | V, E, R |
| Undo the last count | Ctrl+Z | Backspace | Backspace |
| Redo | Ctrl+Shift+Z | — | — |
| Finish the record and start the next | Ctrl+Space | Enter | Enter |
| Save now | Ctrl+S | Right Ctrl+S | — |
| Pause or resume counting | Esc | Right Ctrl+Space | Esc |
| Clear the record (asks first) | Ctrl+Shift+Backspace | — | — |
| Switch profile | Ctrl+P | — | — |
| Zoom back to 100% | Ctrl+0, Ctrl+Num 0 | — | — |
| Show the user guide | F1 | F1 | F1 |

A dash means the profile gives that command no key. Its button still works.

The example profiles can't be changed or deleted. To make your own, copy one and change the copy (see "Changing keys" below).

### Switching profile

The profile list is in the toolbar. It shows the profile in use. To switch:

- click the list and click a profile, or
- press **Ctrl+P** (in the Left hand profile). The list opens: use the up and down arrows to pick a profile and press **Enter**, or press **Esc** to close the list without switching.

The new profile's keys work straight away, and its target becomes the target. Counter remembers the profile you used and starts with it next time. If that profile can't be read when Counter starts (for example, a file still syncing), Counter uses Left hand for now and keeps your choice: once the profile can be read again, Counter uses it again, unless you choose another one meanwhile.

**Switching waits for the end of the record.** If you have counted anything in the current record, Counter asks **Finish the record first?**: **Finish the record and change** finishes it and switches; **Cancel** keeps the profile you have. This keeps every record counted with one profile.

If the profile you switch to uses keys that are not on all keyboards (see "International keyboards" below), Counter warns you, in case your keyboard doesn't have them.

**Switching to a profile with different columns.** If a file is open (or there are records on screen) and the profile you choose has different columns, Counter asks what you want:

- **Start a new file** (the usual choice): Counter saves the open file, or asks about records that aren't in a file yet, then asks where to save the new file and creates it with the new profile's columns.
- **Use it in this file**: the open file keeps every column it has. Columns the new profile doesn't have are shown greyed out and kept as they are, and the new profile's columns are added, empty in the existing records. A message then lists what changed.
- **Cancel** keeps the profile you have.

If the two profiles have the same columns and differ only in their keys, Counter switches without asking.

## Changing keys

Click the **Keys and profiles** tab. Counting is paused while it is open. Changes are saved straight away. To go back to counting, click the **Counting** tab or **Resume**.

### Choosing, copying, renaming and deleting profiles

At the top, **Profile to edit** chooses the profile you are looking at. It can be a different profile from the one in use. A strip at the very top, **Editing: …**, names it and stays in view while you scroll down the tab. When the profile you are editing isn't the one you are counting with, the strip says so plainly, for example "You are editing Test2. You are counting with Test1.", with two buttons:

- **Use Test2** switches to the profile you are editing.
- **Edit Test1** edits the profile you are counting with instead.

- **Copy…** makes a new profile from the one you are looking at. Type a name and click **Copy**. The copy has the same columns, keys, hand and target, and you can change it.
- **Rename…** gives the profile a new name. Type the name and click **Rename**.
- **Delete…** deletes the profile, after asking. Click **Delete** to confirm. You can't delete the profile in use: switch to another one first.
- **Export…** and **Import…** save a profile, or parts of it, to a file and read one back on another laptop. See "Sharing profiles" below.

Two profiles can't have the same name (capitals don't count as a difference, and nor does the way an accented letter was typed: "Café" is one name however its é was entered), and a name can't be empty. Extra spaces and hidden characters are removed from names, as in every other box. A name that belongs to a profile file Counter can't read is taken too, so that profile isn't lost when the file can be read again.

The example profiles can't be renamed, deleted or changed. When you look at one, a note says so and the buttons that would change it are greyed out.

### Hand and target

- **Hand** is the hand the profile is meant for: Left hand, Right hand or Both hands. Counter uses it to warn you about keys the other hand would have to press.
- **Target** is the profile's target. It is used whenever the profile is chosen. If you change the target of the profile in use, it applies from now on: to the current record if it has no counts yet, otherwise from the next record. Typing a target in the main window's Target box changes it too (see "The target" above).

### Assigning a key

The table lists the nine counting categories and every command, with their keys. To change a key:

1. Click **Change…** on the row to replace its keys, or **Add…** to give it another key. (A category or command can have more than one key: Left hand zooms back to 100% with both Ctrl+0 and Ctrl+Num 0.)
2. A window opens and waits. Press the key or chord you want, for example **F** or **Ctrl+Shift+K**. Nothing counts while this window is open.
3. Counter shows the key and tells you about it:
   - if the key is already used for something else, it says so: assigning it here takes it away from the other category or command
   - if the key can't be used at all, it says why, and Assign is greyed out
   - any warnings (see below)
4. If you pressed Right Ctrl, Right Shift or Right Alt (or a left one), you can tick **Only Right Ctrl, not the other one** so that only that side works. Otherwise either side works.
5. Click **Assign**, or **Cancel** to leave the key as it was.

In that window, every key you press is taken as the new key, Esc and Enter too. Use the mouse for **Assign** and **Cancel**. To try another key, just press it.

To remove a key, click the **×** next to it. A command without a key still has its button. A counting category without a key can't be counted until you give it one, and the table warns you.

No key is used twice in a profile. A counting key also covers its Shift chord, because Shift makes no difference to counting keys: if **A** counts Normal, **Shift+A** is taken too.

### Keys you can't use

Almost any key can be a counting key or a command key, on its own or as a chord with Ctrl, Shift or Alt. These can't:

- Ctrl, Shift or Alt on its own (hold it down and press another key to make a chord)
- the Windows key, and chords with it
- chords Windows keeps for itself: Alt+Tab, Alt+F4, Alt+Esc, Alt+Space, Ctrl+Esc, Ctrl+Shift+Esc and Ctrl+Alt+Del

### The keyboard picture

The keyboard picture shows every key, with what's printed on it for your keyboard layout, and what it does in the profile:

- **blue** keys are counting keys
- **purple** keys are commands; a chord shows its modifiers, for example "Ctrl+Undo"
- a **dashed border** marks keys that are not on all keyboards
- an **amber outline** marks a key with a warning

Point at a key to see all its uses.

### Warnings

Counter warns you, but doesn't stop you, when a key:

- is **outside the profile's hand**, for example J in a Left hand profile, or a Right Ctrl chord in a Left hand profile
- is **not on all keyboards** (see "International keyboards" below)
- **may not work where Right Alt is AltGr (most European layouts)**: chords with Ctrl+Alt, or with Right Alt

The warnings show under the key in the table and in the window where you assign a key. The example profiles have a few warnings too: Left hand's Ctrl+P, Ctrl+0 and Ctrl+Shift+Backspace are on the right half of the keyboard, and Right hand's Right Ctrl+S and F1 use keys on the left.

## Columns

A profile decides what is counted and what is calculated. It has two kinds of column:

- **Counting columns**: one for each category you count. Each has a name, which is also its header in the file, and its keys.
- **Calculated columns**: worked out by Counter for each record from other columns. There are two types, **Sum** and **Ratio**.

You change both on the **Keys and profiles** tab. The example profiles can't be changed: copy one first (see "Changing keys" above). Changes are saved straight away. You can't change the columns of the profile in use while the current record has counts: finish the record or clear its counts first.

Counter also fills in four columns itself: SessionID, RecordID, Timestamp and Target. No column or field of yours can have one of these names. (AnimalID and Run # are metadata fields of the example profiles: see "Metadata fields" above.)

### Counting columns

The counting columns are listed in the key table under **Counting columns and their keys**, in the order of the tiles and of the file's columns. Under each name are buttons to change the column:

- **Add counting column…** (below the list) adds a column at the end. Type its name and click **Add**. A new column has no key yet: the editor says "No key: this column can't be counted until it has one". Click **Change…** on its row to give it a key.
- **↑** and **↓** move the column up or down. The tiles and the file's columns follow.
- **Rename…** renames the column (see "Renaming a column" below).
- **Remove…** removes the column from the profile, after asking (see "Removing a column" below).

A column name can't be empty, and two columns can't have the same name (capitals don't count as a difference, and nor does the way an accented letter was typed). This includes calculated columns, metadata fields and Counter's own four columns. Extra spaces and hidden characters are removed from names, as in every other box. **Used by** under a column lists the calculations that use it.

A profile needs at least one counting column. The tiles follow the counting columns: with many columns (30 or more) the tiles get smaller, and the tile area scrolls.

### Calculated columns

The calculated columns are listed under **Calculated columns**, with what each one works out, for example "Normal ÷ Total as a percentage, 2 decimal places". There are exactly two types. You never type a formula: you pick the type and choose its columns from lists.

- **Sum** adds up columns. Choose **All counting columns** to add up every counting column, including ones you add later, or **Only these columns** and tick the ones you want. An empty cell counts as 0.
- **Ratio** divides one column by another. Choose the column to **Divide** and the column to divide it **by**, then how to show it: as a **Percentage** (× 100, the usual choice) or as a **Plain ratio** (× 1), and how many **decimal places** (0 to 6). If the column you divide by is 0, the cell is empty. If either column is empty in a record (not counted), the cell is empty too, so "not counted" never shows as 0%.

**Add Sum…** and **Add Ratio…** open the form for a new column, at the end of the list. **Edit…** opens the form for an existing one. **↑**, **↓**, **Rename…** and **Remove…** work as for counting columns.

Examples, with Normal 30, Free Head 15 and DMR 5 in a record:

- **Total**, a Sum of all counting columns: 50.
- **Heads**, a Sum of only Free Head and DMR: 20.
- **Pct Normal**, a Ratio of Normal ÷ Total as a percentage with 2 decimal places: 60.00.
- **Heads per normal**, a Ratio of Heads ÷ Normal as a plain ratio with 3 decimal places: 0.667.

Some rules keep the calculations simple and safe:

- **A calculation can only use columns above it**: counting columns, or calculated columns earlier in the list. So a calculation can never go round in a circle. Counter won't move a calculation above a column it uses.
- **It can't use Counter's own columns or metadata fields** (such as Run # or Target).
- **Each calculation uses only its own record's row.** There are no totals across records, averages or running totals. For those, open the file in Excel.

In an Excel workbook, each calculated cell is a real Excel formula on the record's own row, such as `=SUM(F2:N2)`, so it updates when you correct a count in Excel. In a CSV file, the values are written as numbers, rounded exactly as on screen. A calculation that uses another calculated column works from that column's exact value, as Excel does, not from its rounded figure, and halves round up as in Excel (2.5 shows as 3). So the screen, the CSV file and the workbook agree. The profile stores each calculation as its type and settings, not as formulas; Counter works out the formulas' column letters when it writes the workbook. See "Formulas and rounding" below.

### Column colours

Each counting column, calculated column and record field can have a colour. Click **Colour…** next to it on the **Keys and profiles** tab, then pick one of the light tints, click **More colours…** to choose any colour in the Windows colour picker, or type a colour as a hex value such as `#FDE2E1`, and click **Use colour**. **No colour** removes it. The example profiles come with colours; copy one to change them.

The colour is used:

- on the column's counting tile, or as a stripe next to a calculated value
- in the records table, for the column's header and cells
- in an Excel workbook, as the fill of the column's header and cells on the Data sheet

Counter picks black or white text to go with each colour, and uses the same text colour in Excel. Colours are stored as exact values, not Excel theme colours, so they look the same on screen, in Excel and on paper. A CSV file can't hold colours: for a CSV file, the colours show only in Counter.

Colour is never the only clue: headers still carry the names, the grey `—` for "not counted" and the **✎** mark for a corrected value still show on coloured cells, and the current record is shown with an outline, not a fill. Changing a colour isn't recorded as a column change; the workbook simply gets the new colour at its next save. You can change a colour while the current record has counts.

### The % shortcut

**Add a % column for every category…** adds, for each counting column, a percentage Ratio column called "Pct" and the column's name: the column ÷ a Sum you choose (normally Total), with 2 decimal places. For example, Pct Free Head is Free Head ÷ Total × 100. Names that are already taken are skipped, so in a copy of an example profile, Pct Normal is kept as it is.

### The target column

**Target compares against** chooses the column the target is compared with. It can be any counting column or Sum column. In the example profiles it is Total. For example, choose Normal to stop when you have counted 100 normal cells, whatever the other counts are.

### Renaming a column

**Rename…** is the way to give a column a new name and keep its values. Type the new name and click **Rename**: Counter then says what will happen and asks you to confirm.

- The column is renamed in the profile, and every calculation that uses it keeps working.
- If this is the profile in use and a file is open, the column is renamed in that file too, with all its values.
- Other files keep the old name. When you open one, the old name is shown greyed out and the new name is added, empty.

Changing a calculated column's name in its **Edit…** form doesn't rename it in files: Counter says so before saving. A file that has the old name keeps it, greyed out with its values, and the new name is added. To keep the values under the new name, use **Rename…** instead.

### Removing a column

**Remove…** says what will happen and asks you to confirm:

- The column is removed from the profile, with its keys.
- Calculations that use it are listed. A Ratio that uses it is removed too, and so is a Sum of only that column. A Sum of other columns as well just stops including it. A Sum of all counting columns, such as Total, no longer includes it.
- If it was the target column, the target compares against Total instead (or the first counting column, if there is no Sum).

The profile is never left with a calculation whose column is missing.

### What happens to a file when columns change

A file keeps every column it has ever had. Counter never drops a column, and never renames one without asking. Columns are matched by their header name. If this is the profile in use and a file is open:

- **Adding a counting column** adds it to the file. In the records already there, its cells are empty: "not counted", which is different from 0 ("counted, none found"). Sums count an empty cell as 0.
- **Removing a column** keeps it in the file, with its values. On screen it is shown greyed out, and new records leave it empty. Calculations that change are worked out again for every record.
- **Renaming a column** with **Rename…** renames it in the file.
- **Changing a calculated column's definition** works it out again for every record, so the file stays consistent. Counter warns you first, and records the old and new definitions in the metadata file.
- **Moving columns** rewrites the file with the columns in the new order.

The file is saved straight away with the change, and the metadata file records it: what changed, the old and new definitions, the time and the session. In the file, Counter's own columns come first (SessionID, RecordID, Timestamp), then the profile's record fields, counting columns and calculated columns in order, then Target, then any columns the profile doesn't have.

The metadata file also records what kind each column is: one of Counter's own, a metadata field, counting or calculated, with its definition. So Counter knows what a greyed-out column was. When you add a counting column with the name of a greyed-out column, Counter keeps the column's values as counts only if it was a counting column (or its kind isn't known, for files from before the metadata file). A column recorded as calculated is never taken over as counts.

In the records table:

- a **grey `—`** is an empty cell: in a counting column it means "not counted" (the column wasn't in the profile when that record was counted). In the file it is a true empty cell. In an Excel workbook, empty cells are shaded with light grey diagonal lines, so you can see them in Excel too.
- a **greyed-out column** is one the profile in use doesn't have. Counter keeps it and its values exactly as they are, but doesn't count or calculate it. Point at its header to see why.

### Opening a file with other columns

You can open a file made with another profile. Counter keeps every column of the file:

- Columns your profile doesn't have are shown greyed out, and their values are left exactly as they are. This includes calculated columns Counter doesn't know how to work out.
- Your profile's columns that the file doesn't have are added: counting columns are empty in the existing records, calculated columns are worked out for them.
- Your profile's calculated columns are worked out again for every record. If a value in the file was different, for example because someone edited a count in Excel, Counter says how many records changed.

If anything like this applies, Counter tells you in a message after it opens the file. Opening a file starts a new session, so Counter saves the file, with these changes, as soon as it opens.

**A header that differs only in capitals.** If the file has a column `normal` and your profile has `Normal`, Counter asks **The same column?** before opening: **Yes, the same column** renames the file's column to your profile's name and keeps its values; **No, keep both** keeps `normal` greyed out and adds `Normal`; **Cancel** doesn't open the file.

**Files from early test versions.** If a profile from an early test version of Counter had a column called RecordID or SessionID, Counter renamed it, for example to `RecordID (profile)`, because it fills in those columns itself. When you open a data file from that time (one without a metadata file), its column of the old name is renamed to match, so its counts stay counts. The message after opening says so.

## Sharing profiles

A profile can move from one laptop to another as a single file, by email, a network share or a USB stick. No server is involved. A lab can also hand out parts of a profile that the people who import them can't change by accident.

A profile is made of five **sections**, which are exported, imported and issued one at a time:

| Section | What it holds |
|---|---|
| **Metadata fields** | the fields and their settings (see "Metadata fields") |
| **Counting columns** | the counting columns, with their colours |
| **Calculated columns** | the Sum and Ratio columns, with their colours, and which column is the target column |
| **Key map** | the counting keys and the command keys |
| **Settings** | the target number, the hand, the default file format and CSV protection |

The profile's name isn't a section. It goes with an export of the whole profile.

The sections fit together: the key map and the calculated columns point at counting columns, and a calculated column can use another one. Whatever you import, the profile that results must be complete, as if you had built it in the editor.

The typical case: the lab issues the metadata fields and the calculated columns, and each technician keeps their own key map. Importing the lab's next version then never touches the keys under the technician's hands.

### For technicians: importing a profile from your lab

1. Save the file you were sent (it ends in `.counterprofile.json`) somewhere on the laptop.
2. Click the **Keys and profiles** tab, then **Import…**, and choose the file.
3. Counter shows what's in it: each section, and for an issued section who issued it and its version. Tick the sections you want. A section from your lab says, for example, **issued by Central Lab QC, version 2: read-only once imported**.
4. Choose where the sections go:
   - **A new profile**: type its name. Sections you don't import are copied from the profile you are looking at on the tab.
   - **An existing profile**: choose one of your own profiles. The example profiles can't be changed, so they aren't offered.
5. Click **Import**.

Before anything changes, Counter checks everything: names, keys, every field and column, and that every column the sections point at is there. If anything is wrong, nothing is imported, and the message says which rule and which item, for example **the calculated column Pct Vacuole uses Vacuole, which wouldn't be a column of the profile**. Every profile stays exactly as it was. A file written by a newer version of Counter is refused too.

Counter also asks first when:

- a section you made yourself would be replaced: an imported section replaces yours, it isn't merged with it
- a read-only section issued by your lab would be replaced by a different one, which then no longer receives your lab's updates
- a key in the file is **not on all keyboards** or **may not work where Right Alt is AltGr (most European layouts)**, as the editor warns
- the profile is the one you are counting with and a file is open: the file's columns change exactly as if you had changed them in the editor (renamed columns are renamed in the file, removed ones are greyed out)
- a section of your own would become a read-only section from your lab, even if it's exactly the same as yours: you could then change it only by making a personal copy
- **The same column, renamed?** Profiles made in early test versions of Counter numbered new columns col1, col2 and so on, so two profiles can use the same number for different columns. If a column in the file has the same number as a column of yours with another name, Counter asks whether it is the same column, renamed. **Yes, it was renamed** imports it under the new name, and everything that used the column follows it. **No, they're different** imports nothing: import into a new profile instead. Columns made since then have numbers that are never shared, so this question doesn't come up for them.

Counter refuses to import:

- a section back into the profile that issued it: that would change nothing except make your own section read-only
- a section whose copy on this laptop can't be read (perhaps written by a newer Counter): Counter won't write over it. Untick it to import the rest.

You can't import into the profile you are counting with while the current record has counts. Finish or clear the record first.

### Read-only sections

A section issued by your lab is **read-only**. On the **Keys and profiles** tab it has a yellow note, for example **🔒 Read-only: Counting columns, issued by Central Lab QC, version 2.**, and every button that would change it is greyed out: adding, removing, renaming, moving, editing and colours. Your own sections stay editable. If only the counting columns are issued, you can still change their keys.

Read-only means that you can't change the section by accident. Your lab can send a new version, and you can make a personal copy.

### A new version from your lab

Import the new file the same way. Counter shows **newer than your version 1** next to the section. A newer version **replaces the section in every profile that uses it**, not only the one you chose, and then lists what changed: what was added, removed, renamed or changed, and which profiles were updated.

- **The same version again** is reported as already up to date, and nothing changes.
- **An older version** can't replace a newer one. Counter shows it as older and can't import it. Untick it to import the rest.

When the counting columns are issued and the key map is your own:

- **a new counting column** comes without a key. Counter points it out after the import: give it a key on the **Keys and profiles** tab.
- **a counting column the new version removes** takes its keys with it. Counter lists the keys it took off, and remembers them. If a later version brings the column back, its keys come back too, unless you have given them to something else meanwhile; Counter says which.

### Make a personal copy

**Make a personal copy**, in the read-only note, turns an issued section of the profile you are looking at into your own. Counter asks first, because the copy no longer receives updates from your lab. A newer version you import later leaves it as it is. Other profiles that use the same issued section keep it.

### For the person who sets up profiles for the lab: exporting

1. On the **Keys and profiles** tab, choose the profile in **Profile to edit** and click **Export…**. It works on any profile, the examples included.
2. Tick the sections to include. All of them are ticked to start with.
3. Click **Export…** and choose where to save. The name starts as the profile's name with `.counterprofile.json` added: a profile called *Bull QC* is offered as `Bull QC.counterprofile.json`.

The file is readable JSON. It records its own format number, the Counter version that wrote it, when it was written, the profile's name (when the whole profile is exported) and each section. Keys are stored by their place on the keyboard (see "International keyboards"), so a file written on a German keyboard puts the keys in the same places on a US one.

### Issued sections and the source name

To hand out sections that people can't change by accident, tick **Issue these sections: read-only for people who import them** and give a **source name**, such as `Central Lab QC`. People see the source name next to each issued section. Every issued section in the file gets an **ID** that stays the same from one release to the next, a **version number**, and the source name.

The examples can't issue sections, because they can't remember the IDs for the next release. Copy the example, then issue from the copy.

Issued sections are read-only only for the people who import them. Your own profile stays editable.

### Releasing a new version

Change the profile, then export the same sections again with **Issue these sections** ticked, from the same profile. Each section keeps its ID. A section that changed since you last issued it gets the next version number, and a section that didn't change keeps its version. After the export, Counter lists each section and its version. A version number is never used twice: if the export file can't be written, its number stays used and the next release takes the next one.

When people import the new file, it updates the section in every one of their profiles that uses it. Issue from the same profile each time. A copy of the profile starts with no releases, so issuing from the copy gives new IDs, which people's Counter treats as different sections.

**Passing a file on doesn't fork it.** An issued section that someone imported is exported with its ID, version and source unchanged, even if they tick **Issue these sections**. Only the profile it was issued from can release a new version.

### Read-only prevents accidents; it isn't security

Issued sections are kept as separate files, with the Windows **read-only** attribute set. That stops a section being changed by mistake in Counter or in a text editor. It isn't protection against someone who means to change it: there's no signature, hash or encryption. Anyone can clear the read-only attribute and edit the file. If the edited file is still valid, Counter uses it. If it isn't, Counter reports it when it starts, the profiles that use it aren't loaded until it is fixed or imported again, and every other profile loads as usual.

### Where the sections are kept

- your own sections stay in the profile's own file in the `profiles` folder
- each issued section is one file in `profiles\issued`, named by its ID, with the read-only attribute set. Profiles that use the same issued section share its one file. When no profile uses it any more, Counter removes it.

Each session in the metadata file (and on a workbook's Metadata sheet) records the ID, version and source of every issued section of its profile. So you can always tell which version of the lab's sections a record was counted with.

## International keyboards

Counter knows each key by where it is on the keyboard, not by the letter printed on it. A profile therefore keeps its keys in the same places on any keyboard. On a French keyboard, the Left hand profile's Normal key is still the key next to Caps Lock, where French keyboards have Q.

- **Labels show your keyboard.** Counter shows the letter printed on your key everywhere: on the tiles, the buttons, the keyboard picture, the table and in messages. On a French keyboard the Normal tile shows **Q**, and Undo shows **Ctrl+W**.
- **Changing the layout.** If the keyboard layout changes, for example when Alt+Shift switches it by accident, the labels change straight away. Counting carries on as before, because the keys are in the same places.
- **Dead keys.** Some keys wait to put an accent on the next letter, such as **^** on a French keyboard. They work as counting keys like any other key, and the next key you press still counts normally.
- **AltGr.** On most European keyboards, Right Alt is **AltGr**, and Windows reports it as Ctrl+Alt. A chord with Ctrl+Alt, or with Right Alt, may then do something else. The editor warns you about these chords.
- **Keys that are not on all keyboards.** Some keyboards have extra keys: the key left of Z on European keyboards, and extra keys on Japanese and Brazilian keyboards. The editor marks these "not on all keyboards". If you switch to a profile that uses one, Counter warns you that your keyboard may not have it.

### The input method message

If a Japanese, Chinese or Korean input method is on, your key presses go to it instead of to Counter, and they aren't counted. When that happens while you are counting, Counter shows a message at the top of the window: "An input method is on…". Turn the input method off to count: click the input indicator on the taskbar (あ, 中 or 한) and switch to English or alphanumeric input, or press the input method's on/off key. The message goes away with your next normal key press.

## Help

Press **F1**, or click **Help** in the toolbar, to read this guide inside Counter.

**Help opens at the part you're in.** On the Counting tab it opens at "Counting", on the Keys and profiles tab at "Changing keys", and in a window or a message at the part that explains it: for example, in the window where you assign a key, at "Assigning a key". Every message and window has a **Help** button that does the same, and so do the messages at the top of the main window ("Not saved", the input method message, the red error message and the **Editing:** strip). F1 and the Help button always open at the same place.

**Help from a message or a window keeps it.** Close Help and you are back in the window or message as you left it, with what you had typed. Counting is paused while Help is open. To close it, click **Close** or press **Esc**. Counter goes back to just as it was, paused or counting, on the same tab.

### Finding your way in the guide

- **The contents** on the left list every section of the guide. The section you are reading is highlighted as you scroll. Click an entry to go there.
- **Search:** type in the search box at the top. Counter highlights every match and goes to the first one, and says how many there are and in which section, for example "3 of 12, in Changing keys". **Enter** or **F3** goes to the next match, **Shift+Enter** or **Shift+F3** to the previous one. Searching finds words anywhere in the guide, in tables and lists too. If nothing matches, it says so. **Ctrl+F** goes to the search box.
- **From the keyboard:** **Tab** moves between the search box, the buttons, the contents and the text. In the contents, the up and down arrows choose an entry and **Enter** goes to it. In the text, the arrow keys, **Page Up**, **Page Down**, **Home** and **End** scroll. A link to another section, such as [Assigning a key](#assigning-a-key), goes there when you press **Enter** on it. **Esc** closes Help.

### The Quick start

The **Quick start** is one short page for a new technician: choosing a profile, starting a file, counting, pausing, undo, finishing a record and how saving works. It is the first entry in the contents.

The Quick start opens by itself when Counter starts, until you untick **Show this at start** at the bottom of it. To have it shown at start again, open Help, choose **Quick start** at the top of the contents and tick the box. The box is there every time the Quick start is shown.

Counter keeps this choice for you alone, in your own Windows account (see "When something goes wrong" below), so another technician who uses Counter on the same laptop still sees the Quick start until they untick it. If Counter starts with a message for you, such as what it recovered after a crash, the Quick start waits until you have answered it.

### Giving Help F1 in your own profiles

The example profiles open Help with **F1**, as other Windows programs do. Profiles you made in an earlier test version keep the keys you gave them, so Help may have no key there. To add F1:

1. Click the **Keys and profiles** tab and choose your profile in **Profile to edit**.
2. In the commands, find **Show the user guide** and click **Add…** (see [Assigning a key](#assigning-a-key)).
3. Press **F1** and click **Assign**.

If F1 is already used for something else in your profile, Counter says so in that window before you assign it.

## Sounds

Click the **Sound on / Sound off** button in the toolbar to switch the beeps and the target alert on or off. The flashes and the Target reached badge still show when sound is off.

Counter remembers the setting and starts with it next time.

## Zoom

To make everything in the window larger or smaller, hold **Ctrl** and turn the mouse wheel (Ctrl+mouse wheel). Each step changes the size by 10%, from 50% up to 200%.

While the zoom isn't 100%, the toolbar shows it, for example **120%**. To go back to 100%, click it or press **Ctrl+0**.

Counter remembers the zoom and starts with it next time.

## Files

Counter saves your records in a file of one of two formats:

- **Excel workbook (.xlsx)**, the default. Everything is in one workbook: the records on a sheet called **Data**, and who counted what, when and how on a sheet called **Metadata**. Calculated columns are real Excel formulas, and each column has its colour. See "Excel workbooks" below.
- **CSV with its metadata file (.csv)**: a plain CSV file for the records, and next to it a **metadata file** (see "The metadata file" below). Choose this when another program needs a CSV file.

Either way, the records have one header row, then one row for each record. Their columns come from the profile: with the example profiles they are SessionID, RecordID, Timestamp, AnimalID, Run #, Normal, Free Head, Abnormal Head, DMR, Proximal, Distal, Tail Defect, Midpiece Defect, Tail Coil, Total, Pct Normal and Target. See "What happens to a file when columns change" above.

The file you choose is the file Counter works in: it saves to it, reopens it and adds records to it. There's no separate export step.

The file buttons are in the toolbar:

- **New** starts a new file. Counter asks for the **Format** of the new file, starting from the profile's default (see "Choosing the format" below), then where to save it, and creates it straight away, so it is saved automatically from the first count. **Cancel** in the Save dialog cancels New, and the open file stays open.
- **Open…** opens a Counter workbook, a Counter CSV file, or a CSV file's metadata file: a CSV file and its metadata file open as a pair. Counter carries on in the file's own format. Its records appear in the table as finished records. A new current record starts with the AnimalID of the last row and the next Run #. Counter checks the file first: see "Checking a file when you open it" below.
- **Save** (Ctrl+S) saves to the open file. If no file is open (for example, counts recovered after a crash with no file), Counter asks where to save them.
- **Save As…** saves a copy to a new file that you choose, in either format (see "Save As in the other format" below).
- **Upload to LIMS…** is under construction (see "Upload to LIMS" below).

The first time Counter asks where to save, the Save dialog starts in your **Documents** folder, or, on a USB install, in the `Counter files` folder on the drive. After that it starts in the folder you last saved in.

When Counter asks where to save, it also checks for a metadata file of the same name whose CSV file isn't there any more (for example because the CSV file was renamed in File Explorer). That metadata file holds another file's history, so Counter asks before replacing it, as Windows does for a file that exists: **OK** replaces it, **Cancel** lets you choose another name.

The name of the open file is shown in the toolbar and in the window title. Next to the name in the toolbar, a label always shows whether your counts are saved:

- **✓ Saved 14:07:45** (green): everything is saved; the time is when the file was last saved.
- **● Not saved yet** (amber): you have changed something since the last save. Counter saves it within a few seconds, or you can press Ctrl+S.
- **● Not saved** (red): Counter tried to save and couldn't. A message at the top of the window says why; see "The "Not saved" message" below.
- **Saving… keep counting** (amber): a large file is being saved. Keep counting: your presses show in the tiles at once and are added when the save ends.

A dot (•) after the name in the window title also means there are counts that haven't been saved yet.

The file holds every finished record, plus the current record if it has any counts.

### Choosing the format

Excel is the format Counter uses unless you choose otherwise. Each profile can have its own default: on the **Keys and profiles** tab, **New files** is **Excel workbook** or **CSV with its metadata file**, and for CSV, **Protect CSV** sets whether new CSV files are protected (see below). The example profiles use Excel. You can still choose another format in **New** for each new file.

### Save As in the other format

**Save As…** asks for the format of the copy, then where to save it. A CSV file can become a workbook, and a workbook a CSV file. The records, the file values, the sessions, the column changes, the hand edits and the record of changes made outside Counter all go with it, and the copy notes where it came from: the **Saved as** section of its metadata lists the file it was saved from, its format, the time and the session. After Save As, Counter works in the copy. The file you saved from is left as it was.

### Upload to LIMS

A LIMS is a laboratory information management system: software that keeps and tracks a lab's results. **Upload to LIMS…** is under construction. For now it only shows a message saying so. It sends nothing, and your counts and files stay as they are.

### Protecting a CSV file against formulas

Excel treats a CSV value that starts with `=`, `+`, `-` or `@` as a formula, even if it's text such as `-see slide 2` or `=SUM(A1)`: it may show an error or another value instead, and saving from Excel can change it. Counter keeps such values exactly as you typed them.

- **In an Excel workbook** there's nothing to do: Counter writes them as text, so Excel never runs them.
- **In a CSV file**, by default, Counter writes them as they are, so scripts read exactly what you typed. When you open such a CSV file, Counter lists those values, by row and column, as a warning. To look at the data in Excel, save it as a workbook.
- **A protected CSV file**: tick **Protect against formulas in Excel** when you choose CSV in New or Save As. Counter then puts a `'` in front of each text value that starts with `=`, `+`, `-` or `@`, so Excel shows it as text. Numbers, such as `-5`, are never changed. The metadata file records that the CSV file is protected, and Counter removes exactly the `'` it added when it reads the file. Other programs, such as a Python or R script, see the `'`. The toolbar shows **CSV, protected**.

### When Counter saves

Once a file is open, you don't need to save by hand. Counter saves the file:

- when you open it, because a new session starts
- when you finish a record, including when a new AnimalID finishes one
- when you correct a value by hand, or change the columns or fields
- 5 seconds after your last change, so a short pause in counting is enough
- before New or Open, so the file you leave is up to date
- when you close the window
- when you press **Save** or Ctrl+S

Before every save, Counter checks that the file hasn't been changed outside Counter since it last saved it (see "Changes made outside Counter" below). It never writes over such a change without asking.

If no file is open (which happens only when counts were recovered with no file), Counter can't save on its own: use **Save As…** to choose a file. When you close the window or press New or Open, Counter asks: **Save**, **Don't save** or **Cancel**.

Each save rewrites the whole file: a workbook with both its sheets, or a CSV file first and then its metadata file. Each file is written as a new copy next to the old one and then swapped in. A crash or power cut during a save leaves either the old file or the new one, never a damaged or empty file. Counter reads each saved file back to check it; in a workbook it also checks that every formula is the one expected and that every stored result is right.

### The "Not saved" message

If Counter can't save, an amber message stays at the top of the window. The most common one is:

"Not saved — the file is open in another program. Your counts are safe and will be saved when the file is free."

This usually means the file is open in Excel, which locks it. Excel locks a workbook for as long as it is open, even if you don't change anything, so close the workbook in Excel to let Counter save. What to do:

- **Keep counting if you want.** Nothing is lost: every count is kept in Counter's recovery journal.
- **Close the file in Excel** (or the other program). Counter tries again every 10 seconds. When the save works, the message goes away and Counter shows "Saved".

While the message is showing:

- **New and Open wait.** Counter won't leave a file that isn't saved. It asks you to free the file and **Try again**, or **Cancel**.
- **Closing the window warns you.** You can choose:
  - **Try again**, after closing the file in the other program.
  - **Close anyway**: your counts stay in the recovery journal, and Counter saves them to the file the next time it starts.
  - **Cancel** goes back to counting.

If the message says Counter found a mistake in what it was about to write, Counter has kept the old file as it was and your counts are in the recovery journal. That message means a bug in Counter. Please report it and include the log file (see "When something goes wrong" below).

Other messages you may see:

- **The records are saved, but the metadata file couldn't be written**: the CSV file has your records, but its metadata file is open elsewhere or read-only. The session details are safe in the recovery journal, and Counter tries again every 10 seconds.
- **Counter can't read the file any more**: the file was damaged, or is still syncing (OneDrive, for example). Counter won't write over it and tries again every 10 seconds. To keep your counts now, use **Save As…**. Closing the window asks whether to save them under another name; New and Open wait until the file can be read or you have used Save As.
- **The file was changed outside Counter**: see "Changes made outside Counter" below. The message has a **Choose…** button.
- **Counter can't write its recovery journal**: usually because Counter is on a USB drive that was taken out. Counting goes on, but the counts not yet saved to a file are only in Counter's memory. Keep Counter open, and put the drive back or use **Save As…** to save them somewhere else. Counter tries again every 10 seconds, and when it can write the journal again, everything goes into it. Closing the window warns you that those counts would be lost: **Try again**, **Save As…**, **Close and lose them** or **Cancel**. Counts already saved to a file stay saved. If the drive is taken out while Counter is running, Counter itself may stop, since it runs from the drive: close Counter before taking the drive out.

Closing the window always works, even when another message is open: the close question replaces it. Each step of closing is written to the log.

### Recovery after a crash

Counter writes every change to its recovery journal the moment you make it, before it shows on screen: each count, undo, redo, clear, finished record, field value, operator, session, target, hand edit, column change, New and Open. The journal is emptied each time the file is saved.

If Counter stops without saving everything (a crash, a power cut, or **Close anyway** while the file was locked), it finds the journal the next time it starts. Before anything else, it puts those changes back into the file and its metadata (a workbook's two sheets, or a CSV file and its metadata file) and tells you what it recovered, for example:

"Counter didn't save everything the last time it ran. It recovered the changes made between 2026-11-01 14:02:10 and 2026-11-01 14:07:45: counts: 37, finished records: 1. They are now saved in counts.csv."

- If the file is still locked, the counts are recovered on screen and the "Not saved" message shows until the file is free.
- If no file was open, the counts are recovered on screen. Use **Save As…** to keep them.
- If Counter can't put the changes back, for example because the file was moved or deleted, it tells you so. The journal is kept in Counter's data folder, renamed to start with `journal-unrecovered-` followed by the date and time.

The journal belongs to Counter, not to your file.

### Checking a file when you open it

Some problems in a file can't be seen in Excel: a cell that holds only spaces, a space after a name, a hidden character pasted in from somewhere else, a row that looks empty but isn't. They break filters, lookups and sums, and they are hard to find. Counter never writes them, and it checks every file you open for them, whoever last edited it.

If the file has any, Counter doesn't open it yet. It lists each problem by row and column in a CSV file, or by sheet and cell in a workbook, for example:

- row 27, AnimalID — trailing space: Bull·12·
- Data!F27, AnimalID — looks empty but isn't: ···

In the list, whitespace is made visible: `·` is a space, `→` is a tab and `°` is a non-breaking space. Hidden characters show as their code, for example `⟨U+200B⟩` for a zero-width space. Row 1 is the header row, as in Excel.

Counter looks for:

- cells holding only spaces, tabs or non-breaking spaces
- spaces before or after the text, and doubled or unusual spaces inside it
- zero-width and control characters
- empty text written as `""` instead of an empty cell
- blank rows, and rows that look empty but aren't
- numbers stored as text
- header problems: column names with extra spaces, columns with no name, and duplicated columns
- a row with no SessionID, or with a SessionID that isn't in the metadata file
- a row with no RecordID, or with a RecordID another row has too
- a SessionID or RecordID column that is missing
- a quote mark that is never closed, which would read the rest of the file into one cell, and text after a closing quote mark (kept exactly as the file has it)
- values Counter never writes: a count below zero, a target below 1, or a field value that doesn't fit its field, such as `3.0` or `three` in Run #, or a value that isn't one of a choice field's choices

In a workbook, Counter also looks for:

- a **Data** or **Metadata** sheet that was renamed, and sheets that aren't Counter's, such as a chart or notes sheet
- formatting outside the data: on cells below the last record or right of the last column, or on whole rows or columns
- a calculated cell that no longer holds its formula, for example because a value was typed over it
- a formula where Counter expects a value, such as a count

Columns your profile doesn't have aren't problems: they are columns from another profile, and Counter keeps them (see "Opening a file with other columns" above). Empty cells in counting columns aren't problems either: they mean "not counted".

You then choose:

- **Clean up…**: Counter asks you to confirm first, because the file is rewritten. If any data would be deleted (in a duplicated column, a column with no name, or a sheet that isn't Counter's), it says where. Clean up never removes a column from another profile. When you click **Clean up**, it removes the extra spaces and hidden characters, writes empty cells as empty, writes numbers as numbers, drops blank rows, duplicated columns and columns with no name, gives a row with no SessionID an unknown session and a row with no RecordID (or a repeated one) a new RecordID, and then opens the file. In a workbook it also names the sheets back, removes sheets that aren't Counter's and formatting outside the data, puts the formulas back in calculated cells, and keeps a formula's result as a value where Counter expects a value. A SessionID that isn't in the metadata is added to it as an unknown session. The metadata records every cell Clean up changed, as a hand edit by Clean up, with the value before written visibly, for example `Bull·12·`.
- **Cancel**: the file isn't opened and isn't changed.

Nothing in the file changes unless you confirm. Some problems can't be cleaned up, for example a missing Timestamp or Target column, a row with too few cells, a count that isn't a whole number, a quote mark that is never closed, or a value Counter never writes: Counter can't know what was meant. It lists them in red and doesn't offer Clean up. Fix them in another program, then open the file again.

**A CSV file saved by Excel as "CSV (Comma delimited)"** isn't UTF-8 text, so letters such as µ or ° can't be read. Counter says so and doesn't change the file: in Excel, choose **File > Save As** and the type **CSV UTF-8 (Comma delimited)**, then open it again.

## Excel workbooks

### The two sheets

A Counter workbook has two sheets:

- **Metadata**, the first sheet: who counted what, when and how (see "The metadata file" below). It is laid out for a person to read: a title, then one section for each kind of information (**Counter**, **File values**, **Sessions**, **Session and file fields**, **Columns**, **Column changes**, **Hand edits and Clean up changes**, **Changes made outside Counter**, **Saved as**), each with its number of entries and a table. A cell that holds a list or a set of values shows it in JSON, for example `{"Stain": "Eosin"}`. `null` means "no value". Counter reads the sheet back exactly as it wrote it.
- **Data**, the second sheet: the records, with the same columns, in the same order, as the CSV file would have. One header row, then one row for each record, and nothing else.

The workbook **opens on Data**, because that's where your records are. The header row is frozen, so it stays in view as you scroll, and the columns are wide enough to read. Counter finds the sheets by their names, not their positions, so the workbook still works if you move a sheet.

**For anyone analysing the files with a script:** read the **Data** sheet by name. Most tools read the first sheet unless you say otherwise, and the first sheet is **Metadata**. For example, in Python:

```
pandas.read_excel("Bull-QC.xlsx", sheet_name="Data")
```

and in R, `readxl::read_excel("Bull-QC.xlsx", sheet = "Data")`. Calculated cells also store their results, so these tools see numbers, not blanks.

### Formulas and rounding

Each calculated cell on the Data sheet is a real Excel formula on its record's own row:

- a **Sum** is `=SUM(...)` of its columns
- a **Ratio** divides one column by the other, × 100 for a percentage, and is **empty** when the column it divides by is 0 or either column is empty: for example `=IF(OR(F2="",N2="",N2=0),"",F2/N2*100)`

If you correct a count in Excel, its Sum and Ratio update at once. A formula keeps full precision, and the cell's number format shows the profile's number of decimal places. Counter works the same way: a calculation that uses another calculated column uses its exact value, and only what is shown and written in a CSV file is rounded, with halves rounded up as Excel does. So a Sum of three Ratios of 33.333… shows 100.00 on screen, in the CSV file and in the workbook alike.

Counter never relies on the results stored in the workbook. When it opens a workbook, it reads the counts and the fields, and works out every calculated column again from the profile.

Whole numbers, such as counts, Run # and Target, are numbers in the workbook. Decimal fields are numbers too, so a value typed as `2.50` is stored as 2.5. Text, including text that looks like a number such as an AnimalID of `007`, stays text. Timestamps are written as text in Counter's format, such as `2026-11-02 14:30:00`, so they read back exactly.

### Empty cells

"Not counted" is a truly empty cell: Counter writes nothing in it. So that you can see empty cells in Excel too, every empty cell in the records is shaded with light grey diagonal lines (by conditional formatting, which also shades a Ratio that is empty).

### Counter owns the workbook

Counter rewrites the whole workbook every time it saves. **Anything added in Excel is lost at Counter's next save**: charts, extra sheets, notes, formatting, and changes to formula cells. Changed values in the records are kept: Counter reads them and saves them again. To make charts or a summary, use a copy of the workbook, or another workbook that reads this one.

Counter checks for some of these when you open the workbook (see "Checking a file when you open it" above), so nothing with data in it is removed without your say.

Excel may ask whether to save changes when you close a Counter workbook, even if you changed nothing, because it recalculates the formulas when it opens it. Choose **Don't Save** if you didn't change anything.

## The metadata file

A CSV file comes with a metadata file, and a workbook keeps the same information on its **Metadata** sheet.

Next to each CSV file, Counter keeps a metadata file with the same name and `.counter.json` instead of `.csv`: `Bull-QC.csv` comes with `Bull-QC.counter.json`. It holds what a plain CSV file can't:

- the sessions: each one's SessionID, start and end time, operator, profile name and version, Counter version, and session values
- the file values
- every column, with its kind and definition
- every column change made while the file was open
- every hand edit and every cell Clean up changed
- each time the CSV file was found changed outside Counter
- whether the CSV file is protected against formulas, and the files it was saved from with Save As

It is JSON, so a person can read it in a text editor. It names its CSV file without a folder, so **keep the two files together**: move, copy or rename them as a pair. Opening either one opens both. New and Save As always create both. A workbook has no separate metadata file.

A copied metadata file, such as File Explorer's `Bull-QC - Copy.counter.json`, still names the original CSV file. Opening it would open the original with the copy's older history, so Counter refuses, changes nothing, and tells you to open the copy's CSV file instead.

Each profile has a version number that goes up every time the profile is saved, so the profile version in a session tells you exactly which keys, columns and fields were used.

### Correcting a finished record

Finished records can't be counted into, but you can correct a count or a record field by hand:

1. Double-click the cell in the records table. From the keyboard: pause counting (**Esc**), move to the cell with the arrow keys, and press **Enter** or **F2**.
2. Type the corrected value and click **Next**. A count is a whole number of 0 or more, or empty for "not counted"; a field must fit its type.
3. Counter shows the old and new values and asks you to confirm. Click **Record the correction**, or **Cancel**.

The calculated columns of that record are worked out again at once, and the file is saved. The metadata records the hand edit: the record's RecordID, the column, the value before, the new value, the time and the session. Because the record is found by its RecordID, the record of the edit stays right even after you sort the rows in Excel.

A corrected cell is marked with **✎** and an amber underline in the records table. Point at it to see the value before. You can't correct Counter's own columns (SessionID, RecordID, Timestamp, Target), calculated columns, greyed-out columns or the current record.

### Changes made outside Counter

Each time it saves a CSV file, Counter notes the file's size, modified time and a fingerprint of its content in the metadata file. When you open a file and its content differs, another program, such as Excel, has changed the file. Counter tells you so before going on, and notes it in the metadata file. It can't tell which values were changed, and says so. A file copied through a zip file or a USB stick keeps its content but not its exact time: that isn't a change, and Counter says nothing.

A workbook is checked the same way: Counter notes the time of each save and a fingerprint of the Data sheet on the Metadata sheet. If the workbook was saved by another program since, or its records changed, Counter tells you before going on:

"Bull-QC.xlsx was changed outside Counter. It wasn't last saved by Counter, so another program, such as Excel, has changed it. Counter can't tell which values were changed. It goes on opening the workbook, recalculates every calculated column, and notes on the Metadata sheet that the workbook was changed outside Counter. Anything else added in Excel (charts, notes, formatting, extra sheets) is lost when Counter saves the workbook."

**While Counter has the file open**, it checks before every save. If the file was changed outside Counter, it doesn't save over the change. It shows "Not saved" and asks what to do:

- **Save As…** (the usual choice): Counter saves its version to a new file, and the changed file stays as it is. Nothing is lost.
- **Reload…**: Counter opens the file as it is now. Its own unsaved changes are dropped, so it asks first and says how many.
- **Overwrite…**: Counter's version replaces the change made outside Counter, which is lost. Counter asks first, and notes in the metadata file that the change was overwritten.
- **Decide later**: Counter keeps your counts in the recovery journal and doesn't save. The **Choose…** button in the message asks again.

If Counter has nothing unsaved when you close the file, the change outside Counter is simply left as it is: for a CSV file, Counter saves only the metadata file; for a workbook, it doesn't save at all.

### Opening a file whose metadata file is missing

If the metadata file isn't next to the CSV file under the expected name, or a workbook has no Metadata sheet, Counter warns you that the traceability information is missing, and offers the following (for a workbook, only **Continue** and **Cancel**):


- **Locate…**: choose the metadata file, for example if it was renamed or moved, or if the CSV file was renamed by hand. Counter checks that it belonged to this CSV file, moves it next to the CSV file under the right name, and updates its pointer. A metadata file whose CSV file is still there belongs to that file, and Counter won't take it.
- **Continue**: Counter creates a new metadata file. The rows already in the file get the SessionID of a session marked "unknown (created before this metadata file)", and the SessionID and RecordID columns are added at the start. Columns your profile doesn't have are recorded with an unknown kind. Files made by Counter versions before 5.0 open this way.
- **Cancel**: the file isn't opened and isn't changed.

## When something goes wrong

Counter never fails silently. If something unexpected goes wrong, a red message at the top of the window says what Counter was doing and what happened. Click **Dismiss** to hide it. The details go into Counter's log file.

### Where Counter keeps its files

Where Counter keeps your settings, profiles, recovery journal and log depends on how it was installed:

| Install | Settings and profiles | Log, recovery journal and your own settings |
|---|---|---|
| On this computer | `%APPDATA%\Counter`, usually `C:\Users\YourName\AppData\Roaming\Counter` | the same folder |
| On a USB drive | `CounterData`, in Counter's folder on the drive | the same folder |
| From source (`RunCounter.bat`) | the folder Counter starts in: `RunCounter.bat` starts it in the app's own folder | `%APPDATA%\Counter` |

Installed on a computer, each Windows user has their own; a USB install keeps one set on the drive. Your data files are wherever you save them. Updating or uninstalling Counter never removes any of these; the install instructions say more.

In that folder:

- the settings: `settings.json` (the profile in use, sound on or off, the zoom, the operator, and the folder the Save dialog last used)
- your own profiles: one file each in the `profiles` folder, named after the profile, for example `profiles\Walk Lab.json`. Issued sections are kept in `profiles\issued` (see "Sharing profiles"). Renaming a profile renames its file. Characters Windows doesn't allow in file names (`\ / : * ? " < > |`) become `_`, so a profile called `Lab 2: left` is kept in `Lab 2_ left.json`; if two profiles would get the same file name, the second gets ` (2)` added. The example profiles come with Counter and aren't kept there.
- the log file: `Counter.log`
- the recovery journal: `journal.jsonl`
- your own settings: `user-settings.json`, which keeps whether the Quick start is shown at start

If Counter can't read one of these when it starts, it tells you:

- **A profile file it can't read** is left exactly as it is, and Counter doesn't use it. The message names the file. Fix it or delete it, then start Counter again. If it was the profile in use, Counter starts with Left hand for now, and goes back to your profile once it can be read. No new profile takes its name or its place meanwhile.
- **A settings file it can't read** is kept under a new name starting with `settings-unreadable-`, and Counter starts with the default settings: Left hand, sound on, zoom 100%.
- **A settings file from a newer version of Counter** is left exactly as it is, so the newer Counter keeps its settings. This version uses the default settings until it closes, and doesn't write the settings file.
- **Your own settings file** is handled the same way: one it can't read is kept under a new name starting with `user-settings-unreadable-`, and one from a newer Counter is left as it is. Either way the Quick start is shown at start, and a change to **Show this at start** lasts until Counter closes.

The settings file also keeps, for each profile, the carried session and file values and the records table's column widths.

If you report a problem, include `Counter.log`. Don't edit or delete the journal while Counter is running.

## Keyboard summary

These are the keys of the Left hand profile, the profile Counter starts with. Other profiles differ: the tiles, the buttons and the Keys and profiles tab always show the keys of the profile in use.

- **A, S, D, F, T, G, V, E, R**: count a cell
- **Esc**: pause or resume counting
- **Ctrl+Z**: undo
- **Ctrl+Shift+Z**: redo
- **Ctrl+Space**: finish the record and start the next
- **Ctrl+S**: save
- **Ctrl+Shift+Backspace**: clear the counts (asks first)
- **Ctrl+P**: switch profile (opens the profile list)
- **Ctrl+mouse wheel**: zoom in or out
- **Ctrl+0** or **Ctrl+Num 0**: zoom back to 100%
- **F1**: open the user guide at the part you're in (see "Help" above)
- **Enter** in a box: keep what you typed
- **Esc** in a box: cancel what you typed
- **Arrow keys** while paused: move through the finished records' cells
- **Enter** or **F2** on a chosen cell while paused: correct it

In a choice list, a choice made with the keyboard takes effect when you press **Enter** or leave the list, and **Esc** puts the old choice back. A choice clicked with the mouse takes effect at once.

Ctrl means either Ctrl key. Every command also has a button in the window.
