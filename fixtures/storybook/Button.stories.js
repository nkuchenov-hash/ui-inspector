export default { title: 'Inspector/Button', render: (args) => {const button=document.createElement('button');button.textContent=args.label;button.style.cssText='min-height:44px;padding:12px 16px';return button;} };
export const Primary = {args: {label:'Inspect'}};
