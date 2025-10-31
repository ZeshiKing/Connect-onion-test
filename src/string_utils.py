def reverse_string(text: str) -> str:
    """Reverse a given string."""
    if not isinstance(text, str):
        raise TypeError("Input must be a string")
    return text[::-1]

def count_vowels(text: str) -> int:
    """Count the number of vowels in a string."""
    if not isinstance(text, str):
        raise TypeError("Input must be a string")
    vowels = "aeiouAEIOU"
    return sum(1 for char in text if char in vowels)

def capitalize_words(text: str) -> str:
    """Capitalize the first letter of each word."""
    if not isinstance(text, str):
        raise TypeError("Input must be a string")
    return ' '.join(word.capitalize() for word in text.split())

def is_palindrome(text: str) -> bool:
    """Check if a string is a palindrome (ignoring case and spaces)."""
    if not isinstance(text, str):
        raise TypeError("Input must be a string")
    cleaned = ''.join(char.lower() for char in text if char.isalnum())
    return cleaned == cleaned[::-1]