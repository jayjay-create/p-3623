<!-- devloop: 0.242.0 508737215 -->
# Coding rules

The rules of this project beyond what a tool enforces.

- A message the page shows in answer to the user is brought into view, and its
  test asserts that it is in the viewport. The control that caused it may be far
  from where the message stands.
- A test of saving to disk asserts what had reached the file when it was synced,
  not only the order of the calls.
- A test of a size limit in the layout uses a viewport width at which the limit
  decides the result.
- Every check the spec names runs in the GitHub workflow, one that does not block
  as a job of its own.
- A test of a reset fills the field first and checks it after the reset. A field
  that was never filled is empty whatever the code does.
- A layout that can wrap is also tested at a width where it has wrapped, where
  the spacing of the one-row case is gone.
