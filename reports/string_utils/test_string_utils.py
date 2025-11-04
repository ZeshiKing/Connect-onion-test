import sys
from pathlib import Path
import pytest
import asyncio

# Correct import based on the actual file name
sys.path.insert(0, str(Path(__file__).parent.parent.parent / 'src'))
from string_utils import DataProcessor, safe_read, normalize_data

# Test class for DataProcessor
class TestDataProcessor:

    @pytest.fixture
    def processor(self):
        """Fixture to create a DataProcessor instance."""
        return DataProcessor(logfile="test_processor.log")

    def test_add_integers(self, processor):
        assert processor.add(2, 3) == 5, "Expected 2 + 3 to equal 5"
    
    def test_add_floats(self, processor):
        assert processor.add(2.5, 3.5) == 6.0, "Expected 2.5 + 3.5 to equal 6.0"
    
    def test_add_string(self, processor):
        assert processor.add("hello", " world") == "hello world", "Expected string concatenation to work"
    
    def test_divide_valid(self, processor):
        assert processor.divide(10, 2) == 5.0, "Expected 10 / 2 to equal 5.0"
    
    def test_divide_by_zero(self, processor):
        with pytest.raises(ValueError, match="Cannot divide by zero."):
            processor.divide(10, 0)

    def test_sqrt_positive(self, processor):
        assert processor.sqrt(4) == 2.0, "Expected sqrt(4) to equal 2.0"
    
    def test_sqrt_zero(self, processor):
        assert processor.sqrt(0) == 0.0, "Expected sqrt(0) to equal 0.0"
    
    def test_sqrt_negative(self, processor):
        with pytest.raises(ValueError, match="Cannot take square root of negative number."):
            processor.sqrt(-1)

    def test_average_empty(self, processor):
        assert processor.average() is None, "Expected average of empty memory to be None"
    
    def test_average_single_value(self, processor):
        processor.add(10, 0)  # Provide both arguments
        assert processor.average() == 10.0, "Expected average of single value to equal that value"

    def test_average_multiple_values(self, processor):
        processor.add(10, 0)  # Provide both arguments
        processor.add(20, 0)  # Provide both arguments
        assert processor.average() == 15.0, "Expected average of 10 and 20 to equal 15.0"

    @pytest.mark.asyncio
    async def test_async_double_numeric(self, processor):
        result = await processor.async_double(5)
        assert result == 10, "Expected async_double(5) to equal 10"

    @pytest.mark.asyncio
    async def test_async_double_non_numeric(self, processor):
        with pytest.raises(TypeError):
            await processor.async_double("string")  # Simplified error checking

    def test_clear_memory(self, processor):
        processor.add(1, 0)  # Provide both arguments
        processor.clear_memory()
        assert processor.memory == [], "Expected memory to be cleared"

    def test_context_manager(self):
        with DataProcessor(logfile="test_context.log") as processor:
            assert processor is not None, "Expected processor to be initialized in context"
        # Check if log file was created
        assert Path("test_context.log").exists(), "Expected log file to be created"

# Test functions for safe_read and normalize_data
class TestUtilityFunctions:

    def test_safe_read_existing_file(self):
        # Create a temporary file for testing
        with open("test_file.txt", "w") as f:
            f.write("Hello, World!")
        assert safe_read("test_file.txt") == "Hello, World!", "Expected to read the content of the file"
    
    def test_safe_read_non_existing_file(self):
        assert safe_read("non_existing_file.txt") is None, "Expected to return None for non-existing file"

    def test_normalize_data_empty(self):
        assert normalize_data([]) == [], "Expected normalization of empty list to return empty list"

    def test_normalize_data_identical_values(self):
        assert normalize_data([5, 5, 5]) == [0.5, 0.5, 0.5], "Expected normalization of identical values to return [0.5]"

    def test_normalize_data_mixed_numeric(self):
        assert normalize_data([1, 2, 3]) == [0.0, 0.5, 1.0], "Expected normalization of [1, 2, 3] to return [0.0, 0.5, 1.0]"

    def test_normalize_data_non_numeric(self):
        with pytest.raises(TypeError):
            normalize_data([1, "string", 3])  # Simplified error checking

    def test_normalize_data_with_negative_values(self):
        assert normalize_data([-1, 0, 1]) == [0.0, 0.5, 1.0], "Expected normalization of [-1, 0, 1] to return [0.0, 0.5, 1.0]"

# To run the tests, use the command: pytest <filename>.py