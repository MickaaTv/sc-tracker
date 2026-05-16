"use strict";
const require$$0 = require("electron");
var preload = {};
const { contextBridge } = require$$0;
contextBridge.exposeInMainWorld("electron", {
  platform: process.platform
});
module.exports = preload;
