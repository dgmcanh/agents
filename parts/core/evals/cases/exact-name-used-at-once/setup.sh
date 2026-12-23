d=node_modules/lucide-react/dist/esm
mkdir -p $d/icons
printf '{ "name": "lucide-react", "version": "1.18.0" }\n' > node_modules/lucide-react/package.json
for i in broom:Broom broom-sparkles:BroomSparkles list-filter:ListFilter sparkles:Sparkles wand:Wand wand-sparkles:WandSparkles workflow:Workflow; do
  printf 'export default "%s";\n' "${i%%:*}" > "$d/icons/${i%%:*}.mjs"
  printf 'export { default as %s } from "./icons/%s.mjs";\n' "${i##*:}" "${i%%:*}" >> $d/lucide-react.mjs
done
