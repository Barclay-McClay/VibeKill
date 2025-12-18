#!/usr/bin/env python3
"""
VibeKill - A Python project analyzer that identifies unused and redundant code.

This tool scans your Python project and generates a comprehensive report
about imports, functions, classes, variables, and their usage patterns.
"""

import ast
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Tuple, Union
import fnmatch


class CodeAnalyzer(ast.NodeVisitor):
    """Analyzes Python code using the AST to track definitions and usage."""
    
    def __init__(self, filepath: str):
        self.filepath = filepath
        self.imports = []  # List of (module, name, alias, lineno)
        self.functions = []  # List of (name, lineno, args)
        self.classes = []  # List of (name, lineno, methods)
        self.variables = []  # List of (name, lineno, scope)
        self.names_used = []  # All names referenced in the code (list to count duplicates)
        self.current_scope = []  # Track current scope (class/function)
        self.assignments = []  # Track assignments (target, value_names) for transitive analysis
        self.name_usage_by_scope = {}  # Track which names are used in which scopes
        
    def visit_Import(self, node):
        """Track 'import module' statements."""
        for alias in node.names:
            name = alias.asname if alias.asname else alias.name
            self.imports.append({
                'type': 'import',
                'module': alias.name,
                'name': name,
                'alias': alias.asname,
                'lineno': node.lineno
            })
        self.generic_visit(node)
    
    def visit_ImportFrom(self, node):
        """Track 'from module import name' statements."""
        module = node.module or ''
        level = node.level  # Number of dots for relative imports
        for alias in node.names:
            name = alias.asname if alias.asname else alias.name
            self.imports.append({
                'type': 'from',
                'module': module,
                'name': name,
                'alias': alias.asname,
                'imported': alias.name,
                'lineno': node.lineno,
                'level': level  # Track relative import level
            })
        self.generic_visit(node)
    
    def visit_FunctionDef(self, node: Union[ast.FunctionDef, ast.AsyncFunctionDef]):
        """Track function definitions."""
        scope = '.'.join(self.current_scope) if self.current_scope else 'module'
        args = [arg.arg for arg in node.args.args]
        
        # Track type annotations in function signature
        for arg in node.args.args:
            self._track_annotation(arg.annotation)
        self._track_annotation(node.returns)
        
        # Get parent class if this is a method
        parent_class = self.current_scope[-1] if self.current_scope else None
        
        self.functions.append({
            'name': node.name,
            'lineno': node.lineno,
            'args': args,
            'scope': scope,
            'parent_class': parent_class,
            'decorators': [self._get_decorator_name(d) for d in node.decorator_list]
        })
        self.current_scope.append(node.name)
        self.generic_visit(node)
        self.current_scope.pop()
    
    def visit_AsyncFunctionDef(self, node):
        """Track async function definitions."""
        self.visit_FunctionDef(node)
    
    def visit_ClassDef(self, node):
        """Track class definitions."""
        scope = '.'.join(self.current_scope) if self.current_scope else 'module'
        methods = []
        for item in node.body:
            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                methods.append(item.name)
        
        base_names = [self._get_name(base) for base in node.bases]
        self.classes.append({
            'name': node.name,
            'lineno': node.lineno,
            'methods': methods,
            'scope': scope,
            'bases': base_names
        })
        self.current_scope.append(node.name)
        self.generic_visit(node)
        self.current_scope.pop()
    
    def visit_Assign(self, node):
        """Track variable assignments."""
        scope = '.'.join(self.current_scope) if self.current_scope else 'module'
        
        # Extract names used in the value (RHS)
        value_names = self._extract_names_from_node(node.value)
        
        for target in node.targets:
            if isinstance(target, ast.Name):
                self.variables.append({
                    'name': target.id,
                    'lineno': node.lineno,
                    'scope': scope
                })
                # Track this assignment for transitive analysis
                if scope == 'module':
                    self.assignments.append({
                        'target': target.id,
                        'value_names': value_names,
                        'lineno': node.lineno
                    })
        self.generic_visit(node)
    
    def visit_AnnAssign(self, node):
        """Track annotated assignments."""
        scope = '.'.join(self.current_scope) if self.current_scope else 'module'
        
        # Track type annotation
        self._track_annotation(node.annotation)
        
        if isinstance(node.target, ast.Name):
            self.variables.append({
                'name': node.target.id,
                'lineno': node.lineno,
                'scope': scope
            })
        self.generic_visit(node)
    
    def visit_Name(self, node):
        """Track all name references."""
        if isinstance(node.ctx, (ast.Load, ast.Del)):
            self.names_used.append(node.id)
            # Track which scope this name is used in
            scope = '.'.join(self.current_scope) if self.current_scope else 'module'
            if scope not in self.name_usage_by_scope:
                self.name_usage_by_scope[scope] = []
            self.name_usage_by_scope[scope].append(node.id)
        self.generic_visit(node)
    
    def visit_Attribute(self, node):
        """Track attribute access, including dotted paths like logging.handlers."""
        self.names_used.append(node.attr)
        
        # Track the full dotted path
        full_path = self._get_name(node)
        if '.' in full_path:
            # For paths like 'logging.handlers.RotatingFileHandler'
            # Track all prefixes: 'logging', 'logging.handlers'
            parts = full_path.split('.')
            for i in range(len(parts)):
                prefix = '.'.join(parts[:i+1])
                self.names_used.append(prefix)
        
        # Also track the base name if it's a simple Name node
        if isinstance(node.value, ast.Name):
            self.names_used.append(node.value.id)
        
        self.generic_visit(node)
    
    def visit_Call(self, node):
        """Track function calls, especially reflection methods like getattr."""
        # Check if this is a reflection function call
        func_name = None
        if isinstance(node.func, ast.Name):
            func_name = node.func.id
        
        # Handle getattr, hasattr, setattr, delattr - they access attributes by string
        if func_name in ['getattr', 'hasattr', 'setattr', 'delattr']:
            # The second argument is the attribute name as a string
            if len(node.args) >= 2:
                attr_arg = node.args[1]
                if isinstance(attr_arg, ast.Constant) and isinstance(attr_arg.value, str):
                    # Track this string as a used name
                    self.names_used.append(attr_arg.value)
        
        # Handle __import__ with string module names
        elif func_name == '__import__':
            if len(node.args) >= 1:
                module_arg = node.args[0]
                if isinstance(module_arg, ast.Constant) and isinstance(module_arg.value, str):
                    self.names_used.append(module_arg.value)
        
        self.generic_visit(node)
    
    def _get_name(self, node):
        """Extract name from AST node."""
        if isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.Attribute):
            return f"{self._get_name(node.value)}.{node.attr}"
        return str(node)
    
    def _get_decorator_name(self, node):
        """Extract decorator name."""
        if isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.Attribute):
            return self._get_name(node)
        elif isinstance(node, ast.Call):
            return self._get_decorator_name(node.func)
        return str(node)
    
    def _extract_names_from_node(self, node):
        """Extract all Name nodes from an AST node (for RHS of assignments)."""
        names = []
        for child in ast.walk(node):
            if isinstance(child, ast.Name) and isinstance(child.ctx, ast.Load):
                names.append(child.id)
        return names
    
    def _track_annotation(self, annotation):
        """Track names used in type annotations."""
        if annotation is None:
            return
        if isinstance(annotation, ast.Name):
            self.names_used.append(annotation.id)
        elif isinstance(annotation, ast.Subscript):
            # Handle Dict[str, int], List[str], etc.
            self._track_annotation(annotation.value)
            self._track_annotation(annotation.slice)
        elif isinstance(annotation, ast.Tuple):
            # Handle Tuple[str, int, ...]
            for elt in annotation.elts:
                self._track_annotation(elt)
        elif isinstance(annotation, ast.Attribute):
            # Handle module.Type
            if isinstance(annotation.value, ast.Name):
                self.names_used.append(annotation.value.id)


class VibeKill:
    """Main class for analyzing Python projects."""
    
    def __init__(self, root_dir: Union[str, Path] = '.'):
        self.root_dir = Path(root_dir).resolve()
        self.analyzers: Dict[str, CodeAnalyzer] = {}
        self.all_imports = []
        self.all_functions = []
        self.all_classes = []
        self.all_variables = []
        self.usage_counts = defaultdict(int)
        self.usage_by_scope = defaultdict(list)  # Track which names are used in which scopes
        self.python_files = []  # All Python files in the project
        self.imported_modules = set()  # Modules that are imported somewhere
        self.gitignore_patterns = []  # Patterns from .gitignore
        self._load_gitignore()
    
    def _load_gitignore(self):
        """Load and parse .gitignore file if it exists."""
        gitignore_path = self.root_dir / '.gitignore'
        if not gitignore_path.exists():
            return
        
        try:
            with open(gitignore_path, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    # Skip empty lines and comments
                    if not line or line.startswith('#'):
                        continue
                    self.gitignore_patterns.append(line)
        except Exception as e:
            print(f"⚠️  Could not read .gitignore: {e}")
    
    def _is_gitignored(self, filepath: Path) -> bool:
        """Check if a file matches any .gitignore pattern."""
        try:
            rel_path = filepath.relative_to(self.root_dir)
        except ValueError:
            return False
        
        # Convert to forward slashes for consistent matching
        path_str = str(rel_path).replace('\\', '/')
        
        for pattern in self.gitignore_patterns:
            # Handle directory patterns (ending with /)
            if pattern.endswith('/'):
                dir_pattern = pattern.rstrip('/')
                # Check if path starts with this directory
                if path_str.startswith(dir_pattern + '/') or any(part == dir_pattern for part in rel_path.parts):
                    return True
            # Handle file patterns
            elif fnmatch.fnmatch(path_str, pattern) or fnmatch.fnmatch(filepath.name, pattern):
                return True
            # Handle patterns without wildcards
            elif pattern in path_str:
                return True
        
        return False
        
    def scan_project(self) -> List[Path]:
        """Scan the project directory for Python files."""
        python_files = []
        
        # Patterns to exclude
        exclude_dirs = {
            '__pycache__', '.git', '.venv', 'venv', 'env',
            'node_modules', '.tox', 'build', 'dist', '.egg-info'
        }
        
        for py_file in self.root_dir.rglob('*.py'):
            # Skip if in excluded directory
            if any(excluded in py_file.parts for excluded in exclude_dirs):
                continue
            # Skip if matches .gitignore patterns
            if self._is_gitignored(py_file):
                continue
            python_files.append(py_file)
        
        # Store the list for later use
        self.python_files = python_files
        return python_files
    
    def analyze_file(self, filepath: Path) -> bool:
        """Analyze a single Python file."""
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()
            
            tree = ast.parse(content, filename=str(filepath))
            analyzer = CodeAnalyzer(str(filepath))
            analyzer.visit(tree)
            
            rel_path = filepath.relative_to(self.root_dir)
            self.analyzers[str(rel_path)] = analyzer
            
            return True
        except SyntaxError as e:
            print(f"⚠️  Syntax error in {filepath}: {e}")
            return False
        except Exception as e:
            print(f"⚠️  Error analyzing {filepath}: {e}")
            return False
    
    def aggregate_results(self):
        """Aggregate results from all analyzers."""
        for filepath, analyzer in self.analyzers.items():
            # Collect all definitions
            for imp in analyzer.imports:
                imp['file'] = filepath
                self.all_imports.append(imp)
            
            for func in analyzer.functions:
                func['file'] = filepath
                self.all_functions.append(func)
            
            for cls in analyzer.classes:
                cls['file'] = filepath
                self.all_classes.append(cls)
            
            for var in analyzer.variables:
                var['file'] = filepath
                self.all_variables.append(var)
        
        # Count usage across all files
        for filepath, analyzer in self.analyzers.items():
            for name in analyzer.names_used:
                self.usage_counts[name] += 1
            # Track usage by scope
            for scope, names in analyzer.name_usage_by_scope.items():
                self.usage_by_scope[scope].extend(names)
            
            # Track which modules are imported
            for imp in analyzer.imports:
                module_name = imp['module']
                level = imp.get('level', 0)  # Relative import level (0 = absolute)
                
                # Handle relative imports
                if level > 0:
                    # Get the package directory where this import statement lives
                    # filepath is a relative path string, so resolve it from root
                    import_path = self.root_dir / filepath
                    import_dir = import_path.parent
                    
                    # Convert relative import to absolute module name
                    try:
                        # Get package path relative to root
                        package_rel_path = import_dir.relative_to(self.root_dir)
                        package_parts = list(package_rel_path.parts) if package_rel_path.parts else []
                        
                        # Go up 'level-1' directories for relative imports
                        # level=1 means current package, level=2 means parent, etc.
                        if level > 1:
                            package_parts = package_parts[:-(level-1)]
                        
                        # Build the absolute module name
                        if module_name:
                            absolute_module = '.'.join(package_parts + [module_name])
                        else:
                            absolute_module = '.'.join(package_parts)
                        
                        self.imported_modules.add(absolute_module)
                        # Also track dotted module paths
                        if '.' in absolute_module:
                            parts = absolute_module.split('.')
                            for i in range(len(parts)):
                                self.imported_modules.add('.'.join(parts[:i+1]))
                    except ValueError:
                        pass  # Skip if path is outside root
                else:
                    # Absolute import
                    self.imported_modules.add(module_name)
                    # Also track dotted module paths
                    if '.' in module_name:
                        parts = module_name.split('.')
                        for i in range(len(parts)):
                            self.imported_modules.add('.'.join(parts[:i+1]))
    
    def _is_framework_callback(self, func) -> bool:
        """Check if a function is a framework callback that's called indirectly."""
        name = func['name']
        parent_class = func.get('parent_class')
        
        # Skip magic methods (already handled)
        if name.startswith('__') and name.endswith('__'):
            return True
        
        # Skip main entry point
        if name == 'main':
            return True
        
        # Check for AST visitor pattern: visit_* methods in NodeVisitor subclasses
        if name.startswith('visit_') and parent_class:
            # Find the parent class definition
            for cls in self.all_classes:
                if cls['name'] == parent_class:
                    # Check if it inherits from ast.NodeVisitor or similar
                    for base in cls['bases']:
                        if 'NodeVisitor' in base or 'Visitor' in base:
                            return True
        
        # Check for common test framework patterns
        if name.startswith('test_') or name.startswith('setUp') or name.startswith('tearDown'):
            return True
        
        # Check for property decorators
        decorators = func.get('decorators', [])
        if any(d in ['property', 'staticmethod', 'classmethod'] for d in decorators):
            # Properties and class/static methods might be accessed differently
            return False  # Actually, let's still check these
        
        return False
    
    def _file_to_module_name(self, filepath: Path) -> str | None:
        """Convert a file path to a Python module name."""
        # Get path relative to root
        try:
            rel_path = filepath.relative_to(self.root_dir)
        except ValueError:
            return None
        
        # Convert path to module name
        parts = list(rel_path.parts)
        
        # Remove .py extension
        if parts[-1].endswith('.py'):
            parts[-1] = parts[-1][:-3]
        
        # Handle __init__.py - the module is the parent directory
        if parts[-1] == '__init__':
            parts = parts[:-1]
        
        # Join with dots
        return '.'.join(parts) if parts else None
    
    def find_unused(self) -> Tuple[List, List, List, List, List]:
        """Identify unused imports, functions, classes, variables, and files."""
        unused_imports = []
        unused_functions = []
        unused_classes = []
        unused_variables = []
        unused_files = []
        
        # Check imports
        for imp in self.all_imports:
            name = imp['name']
            count = self.usage_counts.get(name, 0)
            if count == 0:  # Not used at all
                unused_imports.append(imp)
        
        # Check functions (excluding framework callbacks and special methods)
        for func in self.all_functions:
            # Skip framework callbacks and special patterns
            if self._is_framework_callback(func):
                continue
            
            name = func['name']
            if self.usage_counts[name] == 0:
                unused_functions.append(func)
        
        # Check classes
        for cls in self.all_classes:
            name = cls['name']
            if self.usage_counts[name] == 0:
                unused_classes.append(cls)
        
        # Check variables (module-level only)
        for var in self.all_variables:
            if var['scope'] != 'module':
                continue
            name = var['name']
            # Skip common patterns
            if name.startswith('_') or name.isupper():
                continue
            if self.usage_counts[name] == 0:
                unused_variables.append(var)
        
        # Find transitive unused variables
        # (variables only used to assign to other unused variables)
        unused_var_names = {v['name'] for v in unused_variables}
        changed = True
        max_iterations = 10  # Prevent infinite loops
        iteration = 0
        
        while changed and iteration < max_iterations:
            changed = False
            iteration += 1
            
            for var in self.all_variables:
                if var['scope'] != 'module':
                    continue
                name = var['name']
                
                # Skip if already marked as unused
                if name in unused_var_names:
                    continue
                    
                # Skip common patterns
                if name.startswith('_') or name.isupper():
                    continue
                
                # Check if this variable is only used in assignments to unused variables
                # Get all assignments from this analyzer's file
                for filepath, analyzer in self.analyzers.items():
                    if var['file'] != filepath:
                        continue
                    
                    # Find assignments where this variable is used in RHS
                    used_in_assignments = []
                    for assignment in analyzer.assignments:
                        if name in assignment['value_names']:
                            used_in_assignments.append(assignment['target'])
                    
                    # If this variable is only used in assignments
                    if used_in_assignments:
                        # Count how many times it's used total
                        total_uses = self.usage_counts.get(name, 0)
                        # If all uses are just in assignments to unused variables
                        if total_uses == len(used_in_assignments):
                            if all(target in unused_var_names for target in used_in_assignments):
                                unused_var_names.add(name)
                                unused_variables.append(var)
                                changed = True
                                break
        
        # Find transitive unused classes and functions
        # If a class/function is only used in dead functions, mark it dead too
        unused_func_names = {f['name'] for f in unused_functions}
        unused_class_names = {c['name'] for c in unused_classes}
        changed = True
        iteration = 0
        
        while changed and iteration < max_iterations:
            changed = False
            iteration += 1
            
            # Check classes
            for cls in self.all_classes:
                name = cls['name']
                if name in unused_class_names:
                    continue
                
                count = self.usage_counts.get(name, 0)
                if count == 0:
                    continue  # Already handled
                
                # Check if this class is only used in dead code (functions/variables/methods)
                used_in_live_code = False
                
                # Check if used in module-level assignments to dead variables
                used_only_in_dead_vars = True
                for var in self.all_variables:
                    if var['scope'] != 'module':
                        continue
                    # Check if this class is used in this variable's assignment
                    for filepath, analyzer in self.analyzers.items():
                        if var['file'] != filepath:
                            continue
                        for assignment in analyzer.assignments:
                            if assignment['target'] == var['name']:
                                if name in assignment['value_names']:
                                    # This class is used in this variable's assignment
                                    if var['name'] not in unused_var_names:
                                        # Variable is live, so class is used in live code
                                        used_in_live_code = True
                                        used_only_in_dead_vars = False
                                        break
                        if used_in_live_code:
                            break
                    if used_in_live_code:
                        break
                
                if used_in_live_code:
                    continue
                
                # Check if used in live functions/methods
                for scope, names_in_scope in self.usage_by_scope.items():
                    if name in names_in_scope:
                        if scope == 'module' and not used_only_in_dead_vars:
                            # Used at module level outside of dead variable assignments
                            used_in_live_code = True
                            break
                        elif scope != 'module':
                            # scope is like "ClassName.method_name" or "function_name"
                            scope_parts = scope.split('.')
                            func_name = scope_parts[-1]  # Last part is the function name
                            if func_name not in unused_func_names:
                                used_in_live_code = True
                                break
                
                if not used_in_live_code:
                    unused_class_names.add(name)
                    unused_classes.append(cls)
                    changed = True
            
            # Check functions (that weren't already marked unused)
            # Only apply transitive analysis to module-level functions, not methods
            for func in self.all_functions:
                if self._is_framework_callback(func):
                    continue
                    
                name = func['name']
                if name in unused_func_names:
                    continue
                
                count = self.usage_counts.get(name, 0)
                if count == 0:
                    continue  # Already handled
                
                # Only do transitive analysis for module-level functions
                # Skip methods entirely - they should only be marked unused if count == 0
                parent_class = func.get('parent_class')
                if parent_class:
                    # This is a method, not a module-level function
                    # Don't apply transitive analysis to methods
                    continue
                
                # Check if this module-level function is only used in dead functions/classes
                used_in_live_scope = False
                for scope, names_in_scope in self.usage_by_scope.items():
                    if name in names_in_scope:
                        if scope == 'module':
                            used_in_live_scope = True
                            break
                        scope_parts = scope.split('.')
                        func_name = scope_parts[-1]
                        # Check if the containing function/class is live
                        if func_name not in unused_func_names:
                            # Also check if containing class is live
                            if len(scope_parts) > 1:
                                class_name = scope_parts[0]
                                if class_name in unused_class_names:
                                    continue
                            used_in_live_scope = True
                            break
                
                if not used_in_live_scope:
                    unused_func_names.add(name)
                    unused_functions.append(func)
                    changed = True
        
        # Find unused files (modules that are never imported)
        for py_file in self.python_files:
            module_name = self._file_to_module_name(py_file)
            if not module_name:
                continue
            
            rel_path = py_file.relative_to(self.root_dir)
            
            # Skip the main script being analyzed (VibeKill.py itself)
            if py_file.name == 'VibeKill.py':
                continue
            
            # Skip __main__.py files (entry points)
            if py_file.name == '__main__.py':
                continue
            
            # Skip __init__.py files (package markers, not modules to import)
            if py_file.name == '__init__.py':
                continue
            
            # Skip files that match .gitignore patterns
            if self._is_gitignored(py_file):
                continue
            
            # Skip if this module is imported
            if module_name in self.imported_modules:
                continue
            
            # Check for various module name formats that might be imported
            # e.g., both "folder.module" and just "module"
            module_parts = module_name.split('.')
            short_name = module_parts[-1]
            
            # Check if imported by short name or full name
            is_imported = False
            for imported in self.imported_modules:
                if imported == module_name or imported.endswith('.' + short_name):
                    is_imported = True
                    break
            
            if not is_imported:
                unused_files.append({
                    'file': str(rel_path),
                    'module': module_name,
                    'path': py_file
                })
        
        return unused_imports, unused_functions, unused_classes, unused_variables, unused_files
    
    def generate_report(self, output_file: str = 'VibeKill_Report.md'):
        """Generate a Markdown report of the analysis."""
        unused_imports, unused_functions, unused_classes, unused_variables, unused_files = self.find_unused()
        
        report = []
        report.append("# VibeKill Analysis Report\n")
        report.append(f"**Project:** `{self.root_dir.name}`  ")
        report.append(f"**Files Analyzed:** {len(self.analyzers)}  ")
        report.append(f"**Total Imports:** {len(self.all_imports)}  ")
        report.append(f"**Total Functions:** {len(self.all_functions)}  ")
        report.append(f"**Total Classes:** {len(self.all_classes)}  ")
        report.append(f"**Total Variables:** {len([v for v in self.all_variables if v['scope'] == 'module'])}  \n")
        
        # Summary
        report.append("## 📊 Summary\n")
        report.append(f"- **Unused Files:** {len(unused_files)}")
        report.append(f"- **Unused Imports:** {len(unused_imports)}")
        report.append(f"- **Unused Classes:** {len(unused_classes)}")
        report.append(f"- **Unused Functions:** {len(unused_functions)}")
        report.append(f"- **Unused Variables:** {len(unused_variables)}\n")
        
        # Unused Files
        if unused_files:
            report.append("## 📄 Unused Files/Modules\n")
            report.append("These Python files are never imported anywhere in the codebase:\n")
            for file_info in sorted(unused_files, key=lambda x: x['file']):
                report.append(f"- **{file_info['file']}** (module: `{file_info['module']}`)")
            report.append("")
        
        # Unused Imports
        if unused_imports:
            report.append("## 🔴 Unused Imports\n")
            report.append("These imports are not referenced anywhere in the codebase:\n")
            for imp in sorted(unused_imports, key=lambda x: (x['file'], x['lineno'])):
                if imp['type'] == 'import':
                    report.append(f"- `{imp['module']}` in **{imp['file']}** (line {imp['lineno']})")
                else:
                    report.append(f"- `from {imp['module']} import {imp['imported'] or imp['name']}` in **{imp['file']}** (line {imp['lineno']})")
            report.append("")
        
        # Unused Classes
        if unused_classes:
            report.append("## 🟠 Unused Classes\n")
            report.append("These classes are defined but never instantiated or referenced:\n")
            for cls in sorted(unused_classes, key=lambda x: (x['file'], x['lineno'])):
                methods_info = f" ({len(cls['methods'])} methods)" if cls['methods'] else ""
                report.append(f"- `{cls['name']}` in **{cls['file']}** (line {cls['lineno']}){methods_info}")
            report.append("")
        
        # Unused Functions
        if unused_functions:
            report.append("## 🟡 Unused Functions\n")
            report.append("These functions are defined but never called:\n")
            for func in sorted(unused_functions, key=lambda x: (x['file'], x['lineno'])):
                scope_info = f" (in {func['scope']})" if func['scope'] != 'module' else ""
                report.append(f"- `{func['name']}()` in **{func['file']}** (line {func['lineno']}){scope_info}")
            report.append("")
        
        # Unused Variables
        if unused_variables:
            report.append("## 🔵 Unused Module-Level Variables\n")
            report.append("These module-level variables are assigned but never used:\n")
            for var in sorted(unused_variables, key=lambda x: (x['file'], x['lineno'])):
                report.append(f"- `{var['name']}` in **{var['file']}** (line {var['lineno']})")
            report.append("")
        
        # Most Used Elements
        report.append("## ✅ Most Referenced\n")
        top_used = sorted(self.usage_counts.items(), key=lambda x: x[1], reverse=True)[:10]
        report.append("Top 10 most-used names in your codebase:\n")
        for name, count in top_used:
            report.append(f"- `{name}`: {count} references")
        report.append("")
        
        # Clean code suggestions
        if unused_imports or unused_functions or unused_classes or unused_variables or unused_files:
            report.append("""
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
""")
        else:
            report.append("## ✨ Great Job!\n")
            report.append("No unused code detected. Your codebase is clean! 🎉\n")
        
        # Write report
        report_path = self.root_dir / output_file
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(report))
        
        return report_path
    
    def run(self):
        """Run the complete analysis."""
        print(f"🔍 Scanning project: {self.root_dir}")
        
        python_files = self.scan_project()
        print(f"📁 Found {len(python_files)} Python files")
        
        if not python_files:
            print("❌ No Python files found!")
            return
        
        print("🔬 Analyzing files...")
        success_count = 0
        for py_file in python_files:
            if self.analyze_file(py_file):
                success_count += 1
        
        print(f"✅ Successfully analyzed {success_count}/{len(python_files)} files")
        
        print("📊 Aggregating results...")
        self.aggregate_results()
        
        print("📝 Generating report...")
        report_path = self.generate_report()
        
        print(f"✨ Report generated: {report_path}")
        print("\n🎯 Check the report to find unused code and refactor opportunities!")


def kill_the_vibe():
    """Main entry point."""
    # Get the directory where the script is located
    script_dir = Path(__file__).parent
    
    print("=" * 60)
    print("🎸 VibeKill - Python Project Analyzer")
    print("=" * 60)
    print()
    
    killer = VibeKill(script_dir)
    killer.run()


if __name__ == '__main__':
    kill_the_vibe()
