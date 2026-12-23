# Mini C++ Compiler (if-else, for/while loops, ternary operator)

A simplified C++-like compiler built with **C++**, **LEX**, **YACC**, and **Python** for Compiler Design.

## Implemented Phases
- **Lexical Analysis ([LexicalAnalyser/](LexicalAnalyser/)):** Standalone C++17 single-pass lexer supporting multi-character identifiers, expanded keywords, multi-character operators (`==`, `!=`, `<=`, `>=`, `&&`, `||`, `++`, `--`, `<<`, `>>`, compound assignments, `->`, `::`), `//` and `/* ... */` comments, escape-aware string/character literals, `#` preprocessor directives, numeric validation, line-tracked error reporting, `--tokens` stream output, and `unordered_set` deduplication.
- **Symbol Table & Semantic Checks ([SymbolTable/](SymbolTable/)):** LEX/YACC parser (`sym.l`, `sym.y`) supporting `for` loops, ternary (`?:`) expressions, scoped symbol tables, implicit conversion warnings, and error detection for undeclared variables and variable redeclarations.
- **Abstract Syntax Tree ([AST/](AST/)):** LEX/YACC parser (`ast.l`, `ast.y`) supporting `if`, `for`, `while`, and ternary (`?:`) expressions, generating and printing the AST alongside semantic checks and symbol table output.
- **Intermediate Code Generation ([ICG/](ICG/)):** LEX/YACC parser (`lex.l`, `Yacc.y`) generating Three-Address Code (TAC), quadruple representations, symbol table, and AST output (`ast_tree_output.txt`) for `if`/`else if`/`else`, `while`, and `for` constructs, plus a Python register-allocating assembly generator (`Assembly_Code_Gen.py`).
- **Code Optimization ([Code Opt/codeopt.py](Code%20Opt/codeopt.py)):** Safe, multi-pass Python optimizer operating on quadruples with basic-block splitting, constant folding (no `eval()`), constant & copy propagation, algebraic simplification (`+0`, `*1`, `*0`, `/1`, `x-x`), and CFG-based iterative backward liveness dead code elimination.

## Quick Usage
```bash
# 1. Standalone C++ Lexical Analyzer
cd LexicalAnalyser
g++ -std=c++17 -Wall -Wextra lexicalanalyzer.cpp -o lexicalanalyzer
./lexicalanalyzer lexicalinput.txt --tokens

# 2. Symbol Table / Semantic Analysis
cd ../SymbolTable && bash ex.sh

# 3. Abstract Syntax Tree
cd ../AST && bash ex.sh

# 4. Intermediate Code Generation (TAC & Quadruples)
cd ../ICG && bash run.sh && ./a.out < input.cpp

# 5. Code Optimization
cd "../Code Opt"
python codeopt.py -i inp.txt -o out.txt
```

## Design Strategy
 #### SYMBOL TABLE CREATION
In our symbol table, we have handled error detection as well as expression evaluation. We 
have also covered handling undeclared variables, detecting redeclaration of variables, and 
syntax errors like semicolon missing.

#### INTERMEDIATE CODE GENERATION
Intermediate code generator receives input from its predecessor phase, semantic analyser, 
in the form of an annotated syntax tree. That syntax tree then can be converted into a 
linear representation. Intermediate code tends to be machine independent code.

####  CODE OPTIMIZATION
The code optimizer maintains a key-value mapping that resembles the symbol table 
structure to keep track of variables and their values (possibly after expression evaluation). 
This structure is used to perform constant propagation and constant folding in sequential 
blocks followed by dead code elimination.

#### ERROR HANDLING
As part of our syntax validation, we have made use of an abstract syntax tree. Abstract 
syntax trees are data structures widely used in compilers to represent the structure of 
program code. An AST is usually the result of the syntax analysis phase of a compiler. It 
often serves as an intermediate representation of the program through several stages that 
the compiler requires, and has a strong impact on the final output of the compiler.
Here, our tree that is representing the syntactic flow of our code is generated.
We have made use of %left and %right fields (types of grammar symbols)
We made use of the AST so that we can separate the parsing and validation logic from the 
implementation piece. We used the AST as part of our syntax validation phase so that when 
there is a problem parsing some strange syntax you can just look at the AST parser, where if 
a piece of code is not producing the expected results than you look at the code that 
interprets the AST.

# Team Members
1. Sunad Suhas
2. Eshan Naik
3. Ishita Datta


