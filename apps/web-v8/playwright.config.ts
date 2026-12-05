import {defineConfig} from '@playwright/test';
export default defineConfig({testDir:'./tests',workers:1,timeout:30000,use:{baseURL:'http://127.0.0.1:3008',channel:'msedge',headless:true},reporter:[['list'],['json',{outputFile:'../../docs/v8/phase-2/test-results.json'}]]});
