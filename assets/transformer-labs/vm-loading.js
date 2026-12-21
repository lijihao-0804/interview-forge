(() => {
  'use strict';
  const note = s => `<div class="tl-note">${s}</div>`;
  const row = (...xs) => `<div class="vm-row">${xs.join('')}</div>`;
  const box = (s,k=0) => `<span class="vm-k${k}">${s}</span>`;
  const grid = (n,xs) => `<div class="vm-grid" style="--vm-cols:${n}">${xs.join('')}</div>`;

  function mount(root, fields, draw) {
    root.innerHTML = `<div class="vm-loading">
      <div class="tl-controls">${fields.map(([name,a,b,v]) =>
        `<label>${name} ${Array.isArray(a)
          ? `<select>${a.map((x,i)=>`<option value="${i}">${x}</option>`).join('')}</select>`
          : `<b class="tl-num"></b><input type="range" min="${a}" max="${b}" value="${v}">`}</label>`
      ).join('')}</div>
      <div class="vm-view"></div><div class="tl-result" aria-live="polite"></div></div>`;
    const inputs = [...root.querySelectorAll('input,select')];
    function update() {
      const [view,result] = draw(...inputs.map(el => {
        if (el.type === 'range') el.previousElementSibling.textContent = el.value;
        return Number(el.value);
      }));
      root.querySelector('.vm-view').innerHTML = view;
      root.querySelector('.tl-result').innerHTML = result;
    }
    inputs.forEach(el => el.addEventListener('input',update));
    update();
  }

  window.TransformerLabs.register('vm-init', root => {
    const ops=['读子类编译期常量','创建子类数组','经子类读父类普通静态字段','创建子类实例','调用子类声明的静态方法'];
    mount(root,[['第一次',ops],['第二次',ops]],(a,b)=>{
      let count=0;
      const step=(x,i)=>{
        const before=count;
        count=Math.max(count,x<2?0:x===2?1:2);
        return note('操作 '+i+' · '+ops[x])+grid(2,['父类','子类'].map((s,j)=>box(s+'<br>'+(j>=count?'未初始化':j<before?'已完成':'本次执行 '+(j-before+1)),j>=count?0:j<before?1:2)));
      };
      const view=step(a,1)+step(b,2);
      return [note('起初两类都未初始化，各有静态块，同一加载器，执行均成功。假设常量已内联。')+view,
        `累计执行 ${count} 个类初始化器。数组创建不初始化元素类，普通静态字段只触发声明它的类及必要的父类。`];
    });
  });

  window.TransformerLabs.register('vm-early', root => {
    mount(root,[['顺序',['先快照','先赋值']],['赋给 x 的值',1,20,7],['执行语句数',0,2,1]],(p,v,t)=>{
      const ops=p?['x','y']:['y','x'];
      let x=0,y=0;
      const states=[row(box('准备后'),box('x = 0'),box('y = 0'))];
      ops.slice(0,t).forEach(k=>{
        if(k==='x') x=v;
        else y=x;
        states.push(row(box(k==='x'?'x = '+v:'y = 读取()',1),box('x = '+x,k==='x'?2:0),box('y = '+y,k==='y'?2:0)));
      });
      return [note('两个普通静态 int。读取() 返回 x，通过方法间接访问，避免简单名非法前向引用。')+row(...ops.map((k,i)=>box(k==='x'?'x = '+v:'y = 读取()',i<t?1:0)))+states.join(''),
        `当前 y = ${y}。`+(t===2?'y 保存读取当时的值，后续写 x 不会联动。':'准备阶段先置零，静态赋值按源码顺序执行。')];
    });
  });

  window.TransformerLabs.register('vm-delegate', root => {
    mount(root,[['应用层副本',['存在','缺失']],['插件副本',['存在','缺失']],['插件策略',['父优先','本地优先']]],(a,b,p)=>{
      const path=p?[2,0,1]:[0,1,2], found=path.find(i=>[false,!a,!b][i]);
      const tried=path.slice(0,found===undefined?3:path.indexOf(found)+1);
      return [note('首次加载普通业务类。上层合并启动与平台层，均无副本。只计实际查找字节码的顺序。')+
        grid(2,[box('应用层'+(a?'缺失':'有副本'),a?0:1),box('插件'+(b?'缺失':'有副本'),b?0:1)])+
        tried.map((i,j)=>row(box('第 '+(j+1)+' 站'),box(['上层','应用','插件'][i],1),'→',box(i===found?'定义':'未找到',i===found?2:3))).join(''),
        `查找 ${tried.length} 次。`+(found===undefined?'loadClass 抛出 ClassNotFoundException。':`插件发起请求，由${found===1?'应用':'插件'}加载器定义。`)];
    });
  });

  window.TransformerLabs.register('vm-identity', root => {
    mount(root,[['甲插件接口',['委派给宿主','自己定义']],['乙插件接口',['自己定义','委派给宿主']]],(a,b)=>{
      const ids=[0,a,b?0:2], names=['宿主','甲','乙'];
      return [note('三个加载器使用同名同内容的接口 I。各插件实现仅实现自己解析到的 I，假设加载成功。')+
        grid(3,names.map((s,i)=>box(s+' 看到<br>I · '+names[ids[i]],ids[i]?3:2)))+
        grid(3,ids.flatMap((v,i)=>ids.map((w,j)=>box(names[i]+'→'+names[j]+'<br>'+(v===w?'相同':'不同'),v===w?2:0)))),
        `共 ${new Set(ids).size} 种 I。宿主可接收 ${ids.slice(1).filter(v=>!v).length} 个插件实例。类型身份还包括定义加载器。`];
    });
  });
})();
