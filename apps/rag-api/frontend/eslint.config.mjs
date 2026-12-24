import ts from "typescript-eslint";
export default [
  {
    files: ["**/*.tsx", "**/*.ts"],
    languageOptions: { parser: ts.parser },
    plugins: { "@typescript-eslint": ts.plugin },
    rules: { "@typescript-eslint/no-unused-vars": "error" },
  },
];
