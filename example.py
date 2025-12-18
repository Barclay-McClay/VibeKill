"""Test file to verify dotted import detection."""

# These are intentionally dead
import os               # Standard import that should be detected as dead
from sys import path    # Standard import that should be detected as dead

# These should appear 'used'
import xml.etree          # Standard import that should be detected as used
import xml.etree.ElementTree # Dotted import that should be detected as used

unused_variable = 42  # This should be detected as dead

# When a variable is only assigned to a dead variable, it should be detected as dead itself.
no_real_purpose = True
dead_variable = no_real_purpose

# This should make xml.etree.ElementTree count as used
root = xml.etree.ElementTree.Element('root')  # Magic dotted import access
tree = xml.etree.ElementTree.ElementTree(root) # Multiple uses of the dotted import
dead_var = xml.etree.ElementTree.tostring(root)  # Dead


# Reflection-based method access, and classes more generally
class used_class:
    """Test class with methods accessed via reflection."""

    def some_method(self):
        """This method is called via getattr in another class."""
        unused_class_method_variable = None  # This property is dead, but will not be detected by VibeKill
        pass

    def used_method(self):
        """This one is used."""
        pass

    def dead_method(self):
        """This one is dead."""
        pass

class another_class:
    """Class that accesses methods dynamically."""
    def __init__(self):
        self.some_class_property = None
        self.some_useless_property = None  # This property is dead, but will not be detected by VibeKill

    def do_something(self):
        """Helper method to show browser authentication state."""
        if hasattr(self, 'some_class_property'):
            method = getattr(self.some_class_property, 'some_method', None)
            if method:
                method()

used_variable = used_class()
used_variable.used_method()
another_variable = another_class()
another_variable.do_something()

# Functions that create classes
def dead_helper_function():
    """
    This is an unused function that creates a class.
    This function should be detected as dead, and so should the class it creates.
    """
    return useless_class()

class useless_class:
    """
    This class should be detected as dead
    because it's only used in a dead function.
    """
    pass

class totally_dead:
    """This class is completely dead."""
    pass

class not_useless_class:
    """
    This class should not be detected as dead
    because it's used in a live function.
    """
    def used_method(self):
        """This method is used, so it should not be detected as dead."""
        pass

# This function is used
def live_helper_function():
    """This function is used, so it should not be detected as dead."""
    return not_useless_class()

yet_another_used_variable = live_helper_function()
yet_another_used_variable.used_method()
im_dead = totally_dead()

# Here's a module import from another file in the project
from proper_module import ostensibly_useful_class
useful_instance = ostensibly_useful_class()
useful_instance.do_nothing()