# Python 3.0 Release and Breaking Changes

## Summary
Python 3.0 was released on **December 3, 2008** [1]. Two major changes that broke backward compatibility with Python 2 were the replacement of the `print` statement with a `print()` function [2] and the change of the `/` operator to always perform true division (PEP 238) [3].

## Findings
- **Release date**: Python 3.0 came out on 3 December 2008, as stated in the Wikipedia article on Python 3.0 [1].
- **Print statement → print() function**: The `print` statement of Python 2 (`print "hello"`) was replaced by the `print()` function in Python 3 (`print("hello")`). Code that omitted parentheses would fail [2].
- **Division behavior**: The `/` operator now performs true division, always returning a float, even when both operands are integers. Python 2 used classic (integer) division for ints. This change is documented in PEP 238 and explained in the “What’s New In Python 3.0” guide [3].

## Disagreements and gaps
None. All claims are supported by the cited sources.

## Sources
[1] Wikipedia – “Python 3.0” – released 3 December 2008. https://en.wikipedia.org/wiki/Python_3.0  
[2] Python 3.0 “What’s New” – “Print Is A Function” – https://docs.python.org/3/whatsnew/3.0.html  
[3] Python 3.0 “What’s New” – “Division” (PEP 238) – https://docs.python.org/3/whatsnew/3.0.html
