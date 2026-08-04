# [SECURITY/AST]: Pre-Execution AST Bytecode Validator & Policy Enforcement Middleware

### 🚀 Goal
Implement a security policy middleware (`cortex/security_policy.py`) that inspects dynamically synthesized tools using Python's `ast` module before compilation, preventing unsafe system calls (`os.system('rm -rf /')`, socket binding, unauthorized file modifications).

### 📝 Technical Specification
- Create `cortex/security_policy.py` AST Node Visitor (`SecurityASTValidator`).
- Deny dangerous AST nodes (e.g. `eval()`, `exec()`, `ctypes`, `subprocess` without sandbox flag).
- Intercept tool registrations in `registry.register` and block unsafe dynamic tool additions automatically.
