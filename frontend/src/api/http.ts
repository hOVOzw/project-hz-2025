import axios from "axios";

export const API_TIMEOUT_MS = 2 * 60 * 60 * 1000;

export const http = axios.create({
  baseURL: "",
  timeout: API_TIMEOUT_MS,
});

http.interceptors.request.use((config) => {
  const token = localStorage.getItem("token");
  if (token) {
    config.headers = config.headers ?? {};
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});
