import {defineConfig} from 'vite'; import react from '@vitejs/plugin-react';
const target=process.env.CHAOSLAB_API_TARGET || 'http://127.0.0.1:8000';
export default defineConfig({plugins:[react()],server:{proxy:{'/api':target,'/ws':{target,ws:true}}}});
