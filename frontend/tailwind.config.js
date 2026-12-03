/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Nunito Sans"', "Inter", "system-ui", "-apple-system", "sans-serif"],
      },
      colors: {
        oxd: {
          primary: "#FF7B1D",
          primaryDark: "#E8660C",
          primarySoft: "#FFF3E8",
          gradStart: "#FF920B",
          gradEnd: "#F35C17",
          secondary: "#76BC21",
          secondaryDark: "#64A319",
          secondarySoft: "#F1F9E8",
          canvas: "#F6F5FB",
          ink: "#38455D",
          muted: "#64728C",
          line: "#E8EAEF",
        },
      },
      boxShadow: {
        oxd: "0px 5px 20px -2px rgba(56, 69, 93, 0.07)",
        oxdSide: "4px 0px 26px rgba(56, 69, 93, 0.08)",
        oxdBrand: "0px 16px 35px 0px rgba(0, 0, 0, 0.08)",
      },
    },
  },
  plugins: [],
};
