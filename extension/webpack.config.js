"use strict";

const path = require("path");

/** Bundles the React webview app. The extension host code (src/extension.ts
 * and friends) is compiled separately by plain `tsc` — it runs in Node
 * inside VS Code's extension host and doesn't need bundling. Only the
 * webview, which runs in a sandboxed browser context, needs webpack. */
module.exports = {
  target: "web",
  mode: process.env.NODE_ENV === "production" ? "production" : "development",
  entry: "./src/webview/index.tsx",
  output: {
    path: path.resolve(__dirname, "webview-dist"),
    filename: "main.js",
  },
  resolve: {
    extensions: [".ts", ".tsx", ".js"],
  },
  module: {
    rules: [
      {
        test: /\.tsx?$/,
        use: [
          {
            loader: "ts-loader",
            options: { configFile: path.resolve(__dirname, "tsconfig.json"), transpileOnly: true },
          },
        ],
        exclude: /node_modules/,
      },
      {
        test: /\.css$/,
        use: ["style-loader", "css-loader"],
      },
    ],
  },
  devtool: "source-map",
};
