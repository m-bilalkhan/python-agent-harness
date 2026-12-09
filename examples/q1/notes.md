# When was Python 3.0 released, and what were two major changes that broke compatibility with Python 2?

## Sub-questions
1. What is the release date of Python 3.0?
2. What are two major changes in Python 3.0 that broke compatibility with Python 2?## Sub-question 1: Release date of Python 3.0
- Python 3.0 was released on December 3, 2008. [1]

## Sub-question 2: Two major changes breaking compatibility with Python 2
- Print statement changed to a print function: `print` is now a built-in function calling `print()` instead of a statement. Code using `print "hello"` without parentheses will fail. [2]
- Division operator changed to true division: The `/` operator now performs true division (always returning a float), whereas Python 2 used classic division (integer division when both operands are ints). This is PEP 238. [3][4]
