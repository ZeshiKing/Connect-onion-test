## Structure Overview
Class: DataProcessor (11 methods)
Function: safe_read()
Function: normalize_data()

## Technical Summary
FUNCTIONS:
- safe_read(filepath: str) -> str or None: Reads file content safely; returns None if not found.
- normalize_data(values) -> list: Normalizes a list of numeric values to [0, 1]; raises TypeError if any non-numeric is found.

CLASSES:
- DataProcessor: Processes numeric data and logs operations to file.
  - __init__(logfile: str = "processor.log") -> None: Initializes processor with a logfile.
  - _log(message: str) -> None: Internal helper to write logs.
  - add(a, b) -> Union[int, float, str]: Adds two numbers (or strings if Python allows).
  - divide(a, b) -> float: Divides a by b with safety checks; raises ValueError on division by zero.
  - sqrt(x) -> float: Returns sqrt(x); raises ValueError on negative input.
  - average() -> float or None: Returns average of stored memory; returns None if memory is empty.
  - async_double(x) -> float: Asynchronously doubles a value after a short delay; raises TypeError if x is not numeric.
  - clear_memory() -> None: Clears stored memory and truncates log.
  - __enter__() -> DataProcessor: Enters context and logs the action.
  - __exit__(exc_type, exc_value, traceback) -> bool: Exits context, logs any exceptions, and re-raises them.

ERROR HANDLING:
- Raises ValueError: "Cannot divide by zero." when attempting to divide by zero in divide(a, b).
- Raises ValueError: "Cannot take square root of negative number." when attempting to take the square root of a negative number in sqrt(x).
- Raises TypeError: "x must be numeric." when x is not an int or float in async_double(x).
- Raises TypeError: "All elements must be numeric." when any element in values is non-numeric in normalize_data(values).

PYTHON TYPE BEHAVIOR:
- Operations that fail:
  - Division by zero in divide(a, b) raises ValueError.
  - Taking square root of a negative number in sqrt(x) raises ValueError.
  - Non-numeric input in async_double(x) raises TypeError.
  - Non-numeric elements in normalize_data(values) raises TypeError.

TESTING FOCUS:
- Test add(a, b) with:
  - Positive integers, negative integers, floats, and strings.
- Test divide(a, b) with:
  - Valid divisions, division by zero.
- Test sqrt(x) with:
  - Positive numbers, zero, and negative numbers.
- Test average() with:
  - Empty memory, single value, multiple values.
- Test async_double(x) with:
  - Numeric values (int and float), non-numeric values.
- Test clear_memory() to ensure memory is cleared.
- Test safe_read(filepath) with:
  - Existing file, non-existing file.
- Test normalize_data(values) with:
  - Empty list, list with identical values, list with mixed numeric types, list with non-numeric values.