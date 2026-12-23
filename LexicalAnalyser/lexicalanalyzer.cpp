#include <cctype>
#include <fstream>
#include <iostream>
#include <iterator>
#include <string>
#include <unordered_set>
#include <vector>

struct Token {
    std::string type;
    std::string lexeme;
    int line;
};

struct UniqueTokenList {
    std::vector<std::string> items;
    std::unordered_set<std::string> seen;

    void add(const std::string& value) {
        if (seen.insert(value).second) {
            items.push_back(value);
        }
    }
};

static bool isKeyword(const std::string& word) {
    static const std::unordered_set<std::string> keywords = {
        "alignas", "alignof", "auto", "bool", "break", "case", "catch", "char",
        "class", "const", "constexpr", "continue", "default", "delete", "do",
        "double", "else", "enum", "explicit", "extern", "false", "float", "for",
        "friend", "goto", "if", "inline", "int", "long", "mutable", "namespace",
        "new", "noexcept", "nullptr", "operator", "private", "protected",
        "public", "register", "return", "short", "signed", "sizeof", "static",
        "struct", "switch", "template", "this", "throw", "true", "try",
        "typedef", "typename", "union", "unsigned", "using", "virtual", "void",
        "volatile", "while"
    };
    return keywords.count(word) > 0;
}

static void printList(const std::string& label, const std::vector<std::string>& items,
                      const std::string& sep = ", ") {
    std::cout << label << ": ";
    for (size_t i = 0; i < items.size(); ++i) {
        if (i > 0) {
            std::cout << sep;
        }
        std::cout << items[i];
    }
    std::cout << "\n";
}

int main(int argc, char* argv[]) {
    std::string inputPath = "lexicalinput.txt";
    bool showStream = false;

    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--tokens") {
            showStream = true;
        } else if (arg == "--help" || arg == "-h") {
            std::cout << "Usage: " << argv[0] << " [input_file] [--tokens]\n"
                      << "  input_file  Path to C/C++ source file (default: lexicalinput.txt)\n"
                      << "  --tokens    Also print the ordered (line, type, lexeme) token stream\n";
            return 0;
        } else {
            inputPath = arg;
        }
    }

    std::ifstream fin(inputPath);
    if (!fin.is_open()) {
        std::cerr << "Error: could not open file '" << inputPath << "'\n";
        return 1;
    }

    std::string source((std::istreambuf_iterator<char>(fin)),
                        std::istreambuf_iterator<char>());
    fin.close();

    static const std::unordered_set<std::string> multiCharMathOps = {
        "++", "--", "+=", "-=", "*=", "/=", "%=", "<<", ">>"
    };
    static const std::unordered_set<std::string> multiCharLogicOps = {
        "==", "!=", "<=", ">=", "&&", "||"
    };
    static const std::unordered_set<std::string> multiCharOtherOps = {
        "->", "::"
    };
    static const std::string singleMathOps = "+-*/%=";
    static const std::string singleLogicOps = "<>!&|";
    static const std::string delimiters = ",;(){}[]?:.";

    UniqueTokenList keywords;
    UniqueTokenList identifiers;
    UniqueTokenList mathOps;
    UniqueTokenList logicOps;
    UniqueTokenList numbers;
    UniqueTokenList literals;
    UniqueTokenList preprocessors;
    UniqueTokenList others;
    std::vector<Token> stream;
    std::vector<std::string> errors;

    int commentsSkipped = 0;
    int line = 1;
    bool atLineStart = true;
    const size_t n = source.size();

    for (size_t i = 0; i < n; ) {
        char ch = source[i];
        char next = (i + 1 < n) ? source[i + 1] : '\0';

        // Whitespace and line tracking
        if (ch == '\n') {
            ++line;
            atLineStart = true;
            ++i;
            continue;
        }
        if (ch == '\r' || ch == ' ' || ch == '\t' || ch == '\v' || ch == '\f') {
            ++i;
            continue;
        }

        // Preprocessor directives (e.g. #include <iostream>)
        if (ch == '#' && atLineStart) {
            size_t start = i;
            int startLine = line;
            while (i < n && source[i] != '\n' && source[i] != '\r') {
                ++i;
            }
            std::string directive = source.substr(start, i - start);
            preprocessors.add(directive);
            stream.push_back({"PREPROCESSOR", directive, startLine});
            continue;
        }

        atLineStart = false;

        // Single-line comment: // ...
        if (ch == '/' && next == '/') {
            ++commentsSkipped;
            i += 2;
            while (i < n && source[i] != '\n') {
                ++i;
            }
            continue;
        }

        // Multi-line comment: /* ... */
        if (ch == '/' && next == '*') {
            ++commentsSkipped;
            int startLine = line;
            i += 2;
            bool closed = false;
            while (i < n) {
                if (source[i] == '\n') {
                    ++line;
                }
                if (source[i] == '*' && i + 1 < n && source[i + 1] == '/') {
                    i += 2;
                    closed = true;
                    break;
                }
                ++i;
            }
            if (!closed) {
                errors.push_back("Line " + std::to_string(startLine) +
                                 ": unterminated block comment");
            }
            continue;
        }

        // String and character literals (supports escape sequences)
        if (ch == '"' || ch == '\'') {
            char quote = ch;
            int startLine = line;
            size_t start = i++;
            bool closed = false;
            while (i < n) {
                char c = source[i];
                if (c == '\\' && i + 1 < n) {
                    if (source[i + 1] == '\n') {
                        ++line;
                    }
                    i += 2;
                    continue;
                }
                if (c == quote) {
                    ++i;
                    closed = true;
                    break;
                }
                if (c == '\n') {
                    break;
                }
                ++i;
            }
            std::string lit = source.substr(start, i - start);
            if (!closed) {
                errors.push_back("Line " + std::to_string(startLine) +
                                 ": unterminated literal " + lit);
            } else {
                literals.add(lit);
                stream.push_back({quote == '"' ? "STRING_LITERAL" : "CHAR_LITERAL",
                                  lit, startLine});
            }
            continue;
        }

        // Identifiers and keywords: [A-Za-z_][A-Za-z0-9_]*
        if (std::isalpha(static_cast<unsigned char>(ch)) || ch == '_') {
            size_t start = i++;
            while (i < n && (std::isalnum(static_cast<unsigned char>(source[i])) ||
                             source[i] == '_')) {
                ++i;
            }
            std::string word = source.substr(start, i - start);
            if (isKeyword(word)) {
                keywords.add(word);
                stream.push_back({"KEYWORD", word, line});
            } else {
                identifiers.add(word);
                stream.push_back({"IDENTIFIER", word, line});
            }
            continue;
        }

        // Numeric literals (integers and decimals)
        if (std::isdigit(static_cast<unsigned char>(ch)) ||
            (ch == '.' && std::isdigit(static_cast<unsigned char>(next)))) {
            size_t start = i;
            bool hasDot = false;
            bool invalid = false;
            while (i < n && (std::isdigit(static_cast<unsigned char>(source[i])) ||
                             source[i] == '.')) {
                if (source[i] == '.') {
                    if (hasDot) {
                        invalid = true;
                    }
                    hasDot = true;
                }
                ++i;
            }
            std::string num = source.substr(start, i - start);
            if (invalid) {
                errors.push_back("Line " + std::to_string(line) +
                                 ": invalid numeric literal '" + num + "'");
            } else {
                numbers.add(num);
                stream.push_back({"NUMBER", num, line});
            }
            continue;
        }

        // Two-character operators (checked before single-character operators)
        if (next != '\0') {
            std::string two;
            two += ch;
            two += next;
            if (multiCharMathOps.count(two)) {
                mathOps.add(two);
                stream.push_back({"MATH_OP", two, line});
                i += 2;
                continue;
            }
            if (multiCharLogicOps.count(two)) {
                logicOps.add(two);
                stream.push_back({"LOGIC_OP", two, line});
                i += 2;
                continue;
            }
            if (multiCharOtherOps.count(two)) {
                others.add(two);
                stream.push_back({"DELIMITER", two, line});
                i += 2;
                continue;
            }
        }

        // Single-character operators and delimiters
        std::string one(1, ch);
        if (singleMathOps.find(ch) != std::string::npos) {
            mathOps.add(one);
            stream.push_back({"MATH_OP", one, line});
        } else if (singleLogicOps.find(ch) != std::string::npos) {
            logicOps.add(one);
            stream.push_back({"LOGIC_OP", one, line});
        } else if (delimiters.find(ch) != std::string::npos) {
            others.add(one);
            stream.push_back({"DELIMITER", one, line});
        } else {
            errors.push_back("Line " + std::to_string(line) +
                             ": unexpected character '" + one + "'");
        }
        ++i;
    }

    printList("Keywords", keywords.items);
    printList("Identifiers", identifiers.items);
    printList("Math/Assignment Operators", mathOps.items);
    printList("Relational/Logical Operators", logicOps.items);
    printList("Numerical Values", numbers.items);
    printList("String/Char Literals", literals.items);
    printList("Preprocessor Directives", preprocessors.items);
    printList("Others", others.items, " ");
    std::cout << "Comments Skipped: " << commentsSkipped << "\n";
    std::cout << "Total Tokens: " << stream.size() << "\n";

    if (!errors.empty()) {
        std::cout << "\nLexical Errors:\n";
        for (const auto& err : errors) {
            std::cout << "  - " << err << "\n";
        }
    }

    if (showStream) {
        std::cout << "\nToken Stream:\n";
        for (const auto& tok : stream) {
            std::cout << "  Line " << tok.line << "\t[" << tok.type << "]\t"
                      << tok.lexeme << "\n";
        }
    }

    return errors.empty() ? 0 : 1;
}
