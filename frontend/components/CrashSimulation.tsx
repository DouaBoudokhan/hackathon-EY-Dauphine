"use client";

import { useEffect, useRef, useState, useCallback } from "react";
import { Play, RotateCcw, Turtle, Car as CarIcon, Zap } from "lucide-react";
import { cn } from "@/lib/utils";
import { DamageMapping } from "@/lib/api";

export type CrashType = "front" | "rear" | "left" | "right" | "front-left" | "front-right" | "rear-left" | "rear-right";

interface SimulationProps {
  className?: string;
  crashType?: CrashType;
  affectedParts?: string[];
  damageTypes?: string[];
  onCrashComplete?: () => void;
}

// Detect crash type from damaged parts
export function detectCrashType(damageMappings: DamageMapping[]): { crashType: CrashType; confidence: number; description: string } {
  const affectedParts = damageMappings.map(m => m.part_name.toLowerCase());

  let frontScore = 0;
  let rearScore = 0;
  let leftScore = 0;
  let rightScore = 0;

  affectedParts.forEach(part => {
    if (part.includes('front_bumper') || part.includes('front bumper')) frontScore += 3;
    if (part.includes('hood')) frontScore += 3;
    if (part.includes('front_glass') || part.includes('windshield')) frontScore += 2;
    if (part.includes('front_light') || part.includes('headlight')) frontScore += 2;
    if (part.includes('front_left_light')) { frontScore += 1; leftScore += 1; }
    if (part.includes('front_right_light')) { frontScore += 1; rightScore += 1; }

    if (part.includes('back_bumper') || part.includes('rear_bumper')) rearScore += 3;
    if (part.includes('trunk') || part.includes('tailgate')) rearScore += 3;
    if (part.includes('back_glass') || part.includes('rear_glass')) rearScore += 2;
    if (part.includes('back_light') || part.includes('tail_light')) rearScore += 2;
    if (part.includes('back_left_light')) { rearScore += 1; leftScore += 1; }
    if (part.includes('back_right_light')) { rearScore += 1; rightScore += 1; }

    if (part.includes('front_left_door')) { leftScore += 3; frontScore += 1; }
    if (part.includes('back_left_door')) { leftScore += 3; rearScore += 1; }
    if (part.includes('left_mirror')) leftScore += 2;

    if (part.includes('front_right_door')) { rightScore += 3; frontScore += 1; }
    if (part.includes('back_right_door')) { rightScore += 3; rearScore += 1; }
    if (part.includes('right_mirror')) rightScore += 2;
  });

  const scores = { front: frontScore, rear: rearScore, left: leftScore, right: rightScore };
  const sorted = Object.entries(scores).sort((a, b) => b[1] - a[1]);

  const [primary, primaryScore] = sorted[0];
  const [secondary, secondaryScore] = sorted[1];

  const totalScore = frontScore + rearScore + leftScore + rightScore;
  const confidence = totalScore > 0 ? Math.min(100, (primaryScore / totalScore) * 100 + 20) : 50;

  let crashType: CrashType = "front";
  let description = "Front collision detected";

  if (primaryScore === 0) {
    crashType = "front";
    description = "Default front collision";
  } else if (secondaryScore > 0 && secondaryScore >= primaryScore * 0.5) {
    if (primary === "front" && secondary === "left") {
      crashType = "front-left";
      description = "Front-left corner impact";
    } else if (primary === "front" && secondary === "right") {
      crashType = "front-right";
      description = "Front-right corner impact";
    } else if (primary === "rear" && secondary === "left") {
      crashType = "rear-left";
      description = "Rear-left corner impact";
    } else if (primary === "rear" && secondary === "right") {
      crashType = "rear-right";
      description = "Rear-right corner impact";
    } else if (primary === "left") {
      crashType = "left";
      description = "Left side T-bone collision";
    } else if (primary === "right") {
      crashType = "right";
      description = "Right side T-bone collision";
    } else {
      crashType = primary as CrashType;
      description = `${primary.charAt(0).toUpperCase() + primary.slice(1)} collision`;
    }
  } else {
    crashType = primary as CrashType;
    if (primary === "left") description = "Left side T-bone collision";
    else if (primary === "right") description = "Right side T-bone collision";
    else if (primary === "rear") description = "Rear-end collision";
    else description = "Front collision";
  }

  return { crashType, confidence: Math.round(confidence), description };
}

export function CrashSimulation({
  className,
  crashType = "front",
  affectedParts = [],
  damageTypes = [],
  onCrashComplete
}: SimulationProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const animationRef = useRef<number | null>(null);
  const stateRef = useRef<{
    mainCar: any;
    otherCar: any;
    debris: any[];
    time: number;
    collision: boolean;
    speed: number;
    crashType: CrashType;
  }>({
    mainCar: null,
    otherCar: null,
    debris: [],
    time: 0,
    collision: false,
    speed: 1,
    crashType: crashType,
  });

  const [status, setStatus] = useState("Ready...");
  const [currentSpeed, setCurrentSpeed] = useState("0.0");
  const [currentTime, setCurrentTime] = useState("0.0");
  const [speedMode, setSpeedMode] = useState<"slow" | "normal" | "fast">("normal");
  const [isRunning, setIsRunning] = useState(false);

  useEffect(() => {
    stateRef.current.crashType = crashType;
  }, [crashType]);

  // Car class for both vehicles
  class Car {
    x: number;
    y: number;
    color: string;
    width: number;
    height: number;
    vx: number;
    vy: number;
    angle: number;
    targetAngle: number;
    spin: number;
    damageLevel: number;
    damageSide: string;
    isMainCar: boolean;

    constructor(x: number, y: number, color: string, angle: number = 0, isMain: boolean = true) {
      this.x = x;
      this.y = y;
      this.color = color;
      this.width = 80;
      this.height = 40;
      this.vx = 0;
      this.vy = 0;
      this.angle = angle;
      this.targetAngle = angle;
      this.spin = 0;
      this.damageLevel = 0;
      this.damageSide = "";
      this.isMainCar = isMain;
    }

    draw(ctx: CanvasRenderingContext2D) {
      ctx.save();
      ctx.translate(this.x, this.y);
      ctx.rotate(this.angle);

      // Shadow
      ctx.fillStyle = "rgba(0,0,0,0.3)";
      ctx.beginPath();
      ctx.ellipse(4, 4, this.width / 2 + 2, this.height / 2 + 2, 0, 0, Math.PI * 2);
      ctx.fill();

      // Car body
      const bodyGradient = ctx.createLinearGradient(-this.width / 2, -this.height / 2, this.width / 2, this.height / 2);
      bodyGradient.addColorStop(0, this.darken(this.color, 20));
      bodyGradient.addColorStop(0.5, this.color);
      bodyGradient.addColorStop(1, this.darken(this.color, 30));

      ctx.fillStyle = bodyGradient;
      ctx.beginPath();
      ctx.roundRect(-this.width / 2, -this.height / 2, this.width, this.height, 5);
      ctx.fill();

      // Roof/cabin
      ctx.fillStyle = this.darken(this.color, 10);
      ctx.beginPath();
      ctx.roundRect(-this.width / 4, -this.height / 2 + 5, this.width / 2, this.height - 10, 3);
      ctx.fill();

      // Windows
      ctx.fillStyle = "rgba(135, 206, 250, 0.8)";
      ctx.fillRect(-this.width / 4 + 3, -this.height / 2 + 8, this.width / 2 - 6, this.height - 16);

      // Front (right side in car's local space)
      // Headlights
      if (!this.damageSide.includes("front") || this.damageLevel < 0.5) {
        ctx.fillStyle = "#ffffcc";
        ctx.beginPath();
        ctx.arc(this.width / 2 - 5, -this.height / 3, 5, 0, Math.PI * 2);
        ctx.fill();
        ctx.beginPath();
        ctx.arc(this.width / 2 - 5, this.height / 3, 5, 0, Math.PI * 2);
        ctx.fill();
      }

      // Rear (left side in car's local space)
      // Taillights
      if (!this.damageSide.includes("rear") || this.damageLevel < 0.5) {
        ctx.fillStyle = "#ff3333";
        ctx.fillRect(-this.width / 2, -this.height / 3 - 3, 5, 6);
        ctx.fillRect(-this.width / 2, this.height / 3 - 3, 5, 6);
      }

      // Wheels
      ctx.fillStyle = "#222";
      const wheelW = 12, wheelH = 8;
      // Front wheels
      ctx.fillRect(this.width / 2 - 15, -this.height / 2 - wheelH / 2, wheelW, wheelH);
      ctx.fillRect(this.width / 2 - 15, this.height / 2 - wheelH / 2, wheelW, wheelH);
      // Rear wheels
      ctx.fillRect(-this.width / 2 + 5, -this.height / 2 - wheelH / 2, wheelW, wheelH);
      ctx.fillRect(-this.width / 2 + 5, this.height / 2 - wheelH / 2, wheelW, wheelH);

      // Damage effects
      if (this.damageLevel > 0) {
        ctx.fillStyle = "rgba(50, 50, 50, 0.6)";

        if (this.damageSide.includes("front")) {
          // Crumpled front
          ctx.beginPath();
          ctx.moveTo(this.width / 2 - 15, -this.height / 2);
          ctx.lineTo(this.width / 2, -this.height / 3);
          ctx.lineTo(this.width / 2 - 10, 0);
          ctx.lineTo(this.width / 2, this.height / 3);
          ctx.lineTo(this.width / 2 - 15, this.height / 2);
          ctx.closePath();
          ctx.fill();
        }
        if (this.damageSide.includes("rear")) {
          ctx.beginPath();
          ctx.moveTo(-this.width / 2 + 15, -this.height / 2);
          ctx.lineTo(-this.width / 2, -this.height / 3);
          ctx.lineTo(-this.width / 2 + 10, 0);
          ctx.lineTo(-this.width / 2, this.height / 3);
          ctx.lineTo(-this.width / 2 + 15, this.height / 2);
          ctx.closePath();
          ctx.fill();
        }
        if (this.damageSide.includes("left")) {
          // Left side damage (driver side - bottom edge when facing right)
          ctx.fillRect(-this.width / 3, this.height / 2 - 8, this.width / 1.5, 8);
          ctx.beginPath();
          ctx.moveTo(-this.width / 4, this.height / 2);
          ctx.lineTo(-this.width / 6, this.height / 2 - 12);
          ctx.lineTo(this.width / 6, this.height / 2 - 12);
          ctx.lineTo(this.width / 4, this.height / 2);
          ctx.closePath();
          ctx.fill();
        }
        if (this.damageSide.includes("right")) {
          // Right side damage (passenger side - top edge when facing right)
          ctx.fillRect(-this.width / 3, -this.height / 2, this.width / 1.5, 8);
          ctx.beginPath();
          ctx.moveTo(-this.width / 4, -this.height / 2);
          ctx.lineTo(-this.width / 6, -this.height / 2 + 12);
          ctx.lineTo(this.width / 6, -this.height / 2 + 12);
          ctx.lineTo(this.width / 4, -this.height / 2);
          ctx.closePath();
          ctx.fill();
        }
      }

      ctx.restore();
    }

    darken(color: string, percent: number): string {
      const num = parseInt(color.replace("#", ""), 16);
      const R = Math.max(0, (num >> 16) - Math.round(2.55 * percent));
      const G = Math.max(0, ((num >> 8) & 0xff) - Math.round(2.55 * percent));
      const B = Math.max(0, (num & 0xff) - Math.round(2.55 * percent));
      return "#" + ((R << 16) | (G << 8) | B).toString(16).padStart(6, "0");
    }

    update(deltaTime: number) {
      this.x += this.vx * deltaTime;
      this.y += this.vy * deltaTime;
      this.angle += this.spin * deltaTime;
      this.spin *= 0.92;
      this.vx *= 0.995;
      this.vy *= 0.995;
    }

    getBounds() {
      // Get rotated bounding box corners
      const cos = Math.cos(this.angle);
      const sin = Math.sin(this.angle);
      const hw = this.width / 2;
      const hh = this.height / 2;

      return {
        frontCenter: {
          x: this.x + cos * hw,
          y: this.y + sin * hw
        },
        rearCenter: {
          x: this.x - cos * hw,
          y: this.y - sin * hw
        },
        leftCenter: {
          x: this.x - sin * hh,
          y: this.y + cos * hh
        },
        rightCenter: {
          x: this.x + sin * hh,
          y: this.y - cos * hh
        },
        center: { x: this.x, y: this.y }
      };
    }
  }

  // Debris class
  class Debris {
    x: number;
    y: number;
    vx: number;
    vy: number;
    size: number;
    type: string;
    life: number;
    rotation: number;
    rotationSpeed: number;
    color: string;

    constructor(x: number, y: number, type = "metal", angle: number = 0) {
      this.x = x;
      this.y = y;
      const speed = 80 + Math.random() * 120;
      const spread = (Math.random() - 0.5) * Math.PI * 0.8;
      this.vx = Math.cos(angle + spread) * speed;
      this.vy = Math.sin(angle + spread) * speed - Math.random() * 80;
      this.size = Math.random() * 8 + 3;
      this.type = type;
      this.life = 1;
      this.rotation = Math.random() * Math.PI * 2;
      this.rotationSpeed = (Math.random() - 0.5) * 15;

      if (type === "glass") {
        this.color = `rgba(180, 220, 255, 0.8)`;
        this.size = Math.random() * 5 + 2;
      } else if (type === "spark") {
        this.color = `rgba(255, 200, 50, 0.9)`;
        this.size = Math.random() * 3 + 1;
        this.life = 0.5;
      } else {
        this.color = `hsl(${Math.random() * 30 + 15}, 50%, ${30 + Math.random() * 20}%)`;
      }
    }

    draw(ctx: CanvasRenderingContext2D) {
      ctx.save();
      ctx.translate(this.x, this.y);
      ctx.rotate(this.rotation);
      ctx.globalAlpha = this.life;

      if (this.type === "glass") {
        ctx.fillStyle = this.color;
        ctx.beginPath();
        ctx.moveTo(0, -this.size);
        ctx.lineTo(this.size * 0.7, 0);
        ctx.lineTo(0, this.size);
        ctx.lineTo(-this.size * 0.7, 0);
        ctx.closePath();
        ctx.fill();
      } else if (this.type === "spark") {
        const gradient = ctx.createRadialGradient(0, 0, 0, 0, 0, this.size * 2);
        gradient.addColorStop(0, "rgba(255, 255, 200, 1)");
        gradient.addColorStop(0.5, "rgba(255, 150, 50, 0.8)");
        gradient.addColorStop(1, "rgba(255, 100, 0, 0)");
        ctx.fillStyle = gradient;
        ctx.fillRect(-this.size * 2, -this.size * 2, this.size * 4, this.size * 4);
      } else {
        ctx.fillStyle = this.color;
        ctx.fillRect(-this.size / 2, -this.size / 2, this.size, this.size);
      }

      ctx.restore();
    }

    update(deltaTime: number, groundY: number) {
      this.x += this.vx * deltaTime;
      this.y += this.vy * deltaTime;
      this.vy += 400 * deltaTime; // gravity
      this.rotation += this.rotationSpeed * deltaTime;
      this.life -= deltaTime * (this.type === "spark" ? 2 : 0.4);

      if (this.y > groundY) {
        this.y = groundY;
        this.vy *= -0.3;
        this.vx *= 0.6;
      }
    }
  }

  const checkCarCollision = (car1: Car, car2: Car): boolean => {
    // Improved collision detection with bounding box overlap
    const dx = Math.abs(car1.x - car2.x);
    const dy = Math.abs(car1.y - car2.y);
    
    // Consider car dimensions for more accurate collision
    const widthThreshold = (car1.width + car2.width) / 2.5;
    const heightThreshold = (car1.height + car2.height) / 2.5;
    
    return dx < widthThreshold && dy < heightThreshold;
  };

  const getCrashDescription = (type: CrashType): string => {
    const descriptions: Record<CrashType, string> = {
      "front": "Head-on collision",
      "rear": "Rear-end collision",
      "left": "Left side T-bone",
      "right": "Right side T-bone",
      "front-left": "Front-left corner impact",
      "front-right": "Front-right corner impact",
      "rear-left": "Rear-left corner impact",
      "rear-right": "Rear-right corner impact",
    };
    return descriptions[type];
  };

  const drawScene = useCallback((ctx: CanvasRenderingContext2D, canvas: HTMLCanvasElement) => {
    const { mainCar, otherCar, debris } = stateRef.current;
    const centerX = canvas.width / 2;
    const centerY = canvas.height / 2;

    // Sky gradient
    const skyGradient = ctx.createLinearGradient(0, 0, 0, canvas.height);
    skyGradient.addColorStop(0, "#87CEEB");
    skyGradient.addColorStop(1, "#B0E0E6");
    ctx.fillStyle = skyGradient;
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    // Grass background
    ctx.fillStyle = "#4a7c3f";
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    // Intersection roads (crossroads)
    const roadWidth = 140;
    
    // Horizontal road
    ctx.fillStyle = "#444";
    ctx.fillRect(0, centerY - roadWidth / 2, canvas.width, roadWidth);
    
    // Vertical road
    ctx.fillRect(centerX - roadWidth / 2, 0, roadWidth, canvas.height);
    
    // Intersection center (lighter)
    ctx.fillStyle = "#555";
    ctx.fillRect(centerX - roadWidth / 2, centerY - roadWidth / 2, roadWidth, roadWidth);

    // Road markings - horizontal lane divider
    ctx.strokeStyle = "#fff";
    ctx.lineWidth = 3;
    ctx.setLineDash([20, 15]);
    ctx.beginPath();
    ctx.moveTo(0, centerY);
    ctx.lineTo(centerX - roadWidth / 2, centerY);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(centerX + roadWidth / 2, centerY);
    ctx.lineTo(canvas.width, centerY);
    ctx.stroke();
    
    // Vertical lane divider
    ctx.beginPath();
    ctx.moveTo(centerX, 0);
    ctx.lineTo(centerX, centerY - roadWidth / 2);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(centerX, centerY + roadWidth / 2);
    ctx.lineTo(centerX, canvas.height);
    ctx.stroke();
    ctx.setLineDash([]);

    // Road edges - yellow lines
    ctx.fillStyle = "#ffcc00";
    // Horizontal road edges
    ctx.fillRect(0, centerY - roadWidth / 2, canvas.width, 3);
    ctx.fillRect(0, centerY + roadWidth / 2 - 3, canvas.width, 3);
    // Vertical road edges
    ctx.fillRect(centerX - roadWidth / 2, 0, 3, canvas.height);
    ctx.fillRect(centerX + roadWidth / 2 - 3, 0, 3, canvas.height);

    // Draw cars
    if (otherCar) otherCar.draw(ctx);
    if (mainCar) mainCar.draw(ctx);

    // Draw debris on top
    debris.forEach((d: Debris) => d.draw(ctx));
  }, []);

  const init = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const type = stateRef.current.crashType;
    const centerY = canvas.height - 70;

    let mainX, mainY, mainAngle, otherX, otherY, otherAngle;
    const mainColor = "#cc2222"; // Red car (your car)
    const otherColor = "#2244aa"; // Blue car (other car)

    switch (type) {
      case "front": // Head-on collision
        mainX = 80;
        mainY = centerY - 15;
        mainAngle = 0;
        otherX = canvas.width - 80;
        otherY = centerY - 15;
        otherAngle = Math.PI; // Facing left
        break;

      case "rear": // Rear-ended
        mainX = canvas.width / 2;
        mainY = centerY - 15;
        mainAngle = 0;
        otherX = 80;
        otherY = centerY - 15;
        otherAngle = 0; // Same direction, coming from behind
        break;

      case "left": // T-bone from left
        mainX = canvas.width / 2 + 80;
        mainY = centerY - 15;
        mainAngle = 0; // Facing right
        otherX = canvas.width / 2;
        otherY = 50; // Start above, to hit left (driver) side
        otherAngle = Math.PI / 2; // Facing down
        break;

      case "right": // T-bone from right
        mainX = canvas.width / 2 - 80;
        mainY = centerY - 15;
        mainAngle = 0; // Facing right
        otherX = canvas.width / 2 - 20;
        otherY = centerY + 80; // Start below, to hit right (passenger) side
        otherAngle = -Math.PI / 2; // Facing up
        break;

      case "front-left":
        mainX = 100;
        mainY = centerY;
        mainAngle = Math.PI / 12;
        otherX = canvas.width - 100;
        otherY = centerY - 40;
        otherAngle = Math.PI + Math.PI / 8;
        break;

      case "front-right":
        mainX = 100;
        mainY = centerY - 30;
        mainAngle = -Math.PI / 12;
        otherX = canvas.width - 100;
        otherY = centerY + 10;
        otherAngle = Math.PI - Math.PI / 8;
        break;

      case "rear-left":
        mainX = canvas.width / 2 + 50;
        mainY = centerY;
        mainAngle = 0;
        otherX = 80;
        otherY = centerY + 30;
        otherAngle = Math.PI / 10;
        break;

      case "rear-right":
        mainX = canvas.width / 2 + 50;
        mainY = centerY - 30;
        mainAngle = 0;
        otherX = 80;
        otherY = centerY - 60;
        otherAngle = -Math.PI / 10;
        break;

      default:
        mainX = 80;
        mainY = centerY;
        mainAngle = 0;
        otherX = canvas.width - 80;
        otherY = centerY;
        otherAngle = Math.PI;
    }

    stateRef.current.mainCar = new Car(mainX, mainY, mainColor, mainAngle, true);
    stateRef.current.otherCar = new Car(otherX, otherY, otherColor, otherAngle, false);
    stateRef.current.debris = [];
    stateRef.current.time = 0;
    stateRef.current.collision = false;

    drawScene(ctx, canvas);
  }, [drawScene]);

  const handleCollision = useCallback(() => {
    const { mainCar, otherCar, debris, crashType } = stateRef.current;
    const canvas = canvasRef.current;
    if (!mainCar || !otherCar || !canvas) return;

    // Collision point
    const collisionX = (mainCar.x + otherCar.x) / 2;
    const collisionY = (mainCar.y + otherCar.y) / 2;

    // Determine damage sides
    let mainDamage = "front";
    let otherDamage = "front";

    if (crashType === "rear") {
      mainDamage = "rear";
      otherDamage = "front";
    } else if (crashType === "left") {
      mainDamage = "left"; // Main car hit on left (top) side
      otherDamage = "front"; // Other car hits with front
    } else if (crashType === "right") {
      mainDamage = "right"; // Main car hit on right (bottom) side
      otherDamage = "front"; // Other car hits with front
    } else if (crashType.includes("left")) {
      mainDamage = crashType;
      otherDamage = "front";
    } else if (crashType.includes("right")) {
      mainDamage = crashType;
      otherDamage = "front";
    }

    mainCar.damageLevel = 1;
    mainCar.damageSide = mainDamage;
    otherCar.damageLevel = 1;
    otherCar.damageSide = otherDamage;

    // Calculate bounce directions
    const dx = mainCar.x - otherCar.x;
    const dy = mainCar.y - otherCar.y;
    const dist = Math.sqrt(dx * dx + dy * dy) || 1;
    const nx = dx / dist;
    const ny = dy / dist;

    // Apply impact forces
    const impactForce = 120;
    mainCar.vx = nx * impactForce * 0.7;
    mainCar.vy = ny * impactForce * 0.7;
    otherCar.vx = -nx * impactForce * 0.5;
    otherCar.vy = -ny * impactForce * 0.5;

    // Add spin based on impact angle
    if (crashType === "left" || crashType.includes("left")) {
      mainCar.spin = 0.8 + Math.random() * 0.5;
      otherCar.spin = -0.3;
    } else if (crashType === "right" || crashType.includes("right")) {
      mainCar.spin = -0.8 - Math.random() * 0.5;
      otherCar.spin = 0.3;
    } else {
      mainCar.spin = (Math.random() - 0.5) * 0.6;
      otherCar.spin = (Math.random() - 0.5) * 0.4;
    }

    // Create debris
    const debrisAngle = Math.atan2(dy, dx);

    for (let i = 0; i < 30; i++) {
      const type = Math.random() < 0.35 ? "glass" : "metal";
      debris.push(new Debris(
        collisionX + (Math.random() - 0.5) * 30,
        collisionY + (Math.random() - 0.5) * 20,
        type,
        debrisAngle + Math.PI
      ));
    }

    // Sparks
    for (let i = 0; i < 25; i++) {
      const spark = new Debris(
        collisionX + (Math.random() - 0.5) * 20,
        collisionY + (Math.random() - 0.5) * 15,
        "spark",
        debrisAngle + Math.PI + (Math.random() - 0.5) * Math.PI
      );
      debris.push(spark);
    }
  }, []);

  const animate = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const deltaTime = 0.016;
    const state = stateRef.current;
    state.time += deltaTime;
    const groundY = canvas.height - 40;

    state.mainCar?.update(deltaTime);
    state.otherCar?.update(deltaTime);

    // Check collision
    if (!state.collision && state.mainCar && state.otherCar) {
      if (checkCarCollision(state.mainCar, state.otherCar)) {
        state.collision = true;
        handleCollision();
      }
    }

    // Update debris
    state.debris = state.debris.filter((d: Debris) => {
      d.update(deltaTime, groundY);
      return d.life > 0;
    });

    // Check if simulation should end
    const mainSpeed = state.mainCar ? Math.sqrt(state.mainCar.vx ** 2 + state.mainCar.vy ** 2) : 0;
    const otherSpeed = state.otherCar ? Math.sqrt(state.otherCar.vx ** 2 + state.otherCar.vy ** 2) : 0;

    if (state.collision && mainSpeed < 2 && otherSpeed < 2 && state.debris.length < 5) {
      setStatus("💥 CRASH COMPLETE!");
      setIsRunning(false);
      onCrashComplete?.();
      drawScene(ctx, canvas);
      return;
    }

    drawScene(ctx, canvas);

    setCurrentSpeed(mainSpeed.toFixed(1));
    setCurrentTime(state.time.toFixed(1));

    if (!state.collision) {
      setStatus(`🚗 ${getCrashDescription(state.crashType)}...`);
    } else {
      setStatus("💥 IMPACT!");
    }

    animationRef.current = requestAnimationFrame(animate);
  }, [drawScene, handleCollision, onCrashComplete]);

  const startCrash = useCallback(() => {
    if (animationRef.current) {
      cancelAnimationFrame(animationRef.current);
    }

    init();

    const speedMultiplier = speedMode === "slow" ? 0.6 : speedMode === "fast" ? 1.5 : 1;
    const baseSpeed = 180 * speedMultiplier;
    const type = stateRef.current.crashType;
    const { mainCar, otherCar } = stateRef.current;

    // Set velocities based on crash type
    switch (type) {
      case "front":
        mainCar.vx = baseSpeed;
        mainCar.vy = 0;
        otherCar.vx = -baseSpeed * 0.9;
        otherCar.vy = 0;
        break;

      case "rear":
        mainCar.vx = baseSpeed * 0.3; // Slow moving
        mainCar.vy = 0;
        otherCar.vx = baseSpeed * 1.2; // Fast from behind
        otherCar.vy = 0;
        break;

      case "left":
        mainCar.vx = baseSpeed * 0.5; // Main car moving forward
        mainCar.vy = 0;
        otherCar.vx = 0; // Other car not moving horizontally
        otherCar.vy = baseSpeed * 1.2; // Moving downward to hit from above (left side)
        break;

      case "right":
        mainCar.vx = baseSpeed * 0.5; // Main car moving forward
        mainCar.vy = 0;
        otherCar.vx = 0; // Other car not moving horizontally  
        otherCar.vy = -baseSpeed * 1.2; // Moving upward to hit from below (right side)
        break;

      case "front-left":
        mainCar.vx = baseSpeed * Math.cos(mainCar.angle);
        mainCar.vy = baseSpeed * Math.sin(mainCar.angle);
        otherCar.vx = -baseSpeed * 0.8 * Math.cos(otherCar.angle - Math.PI);
        otherCar.vy = -baseSpeed * 0.8 * Math.sin(otherCar.angle - Math.PI);
        break;

      case "front-right":
        mainCar.vx = baseSpeed * Math.cos(mainCar.angle);
        mainCar.vy = baseSpeed * Math.sin(mainCar.angle);
        otherCar.vx = -baseSpeed * 0.8 * Math.cos(otherCar.angle - Math.PI);
        otherCar.vy = -baseSpeed * 0.8 * Math.sin(otherCar.angle - Math.PI);
        break;

      case "rear-left":
      case "rear-right":
        mainCar.vx = baseSpeed * 0.3;
        mainCar.vy = 0;
        otherCar.vx = baseSpeed;
        otherCar.vy = baseSpeed * 0.2 * (type === "rear-left" ? 1 : -1);
        break;

      default:
        mainCar.vx = baseSpeed;
        otherCar.vx = -baseSpeed;
    }

    stateRef.current.speed = speedMultiplier;
    setIsRunning(true);
    animationRef.current = requestAnimationFrame(animate);
  }, [init, animate, speedMode]);

  const resetSimulation = useCallback(() => {
    if (animationRef.current) {
      cancelAnimationFrame(animationRef.current);
      animationRef.current = null;
    }
    init();
    setStatus("Ready...");
    setCurrentSpeed("0.0");
    setCurrentTime("0.0");
    setIsRunning(false);
  }, [init]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const resizeCanvas = () => {
      canvas.width = canvas.offsetWidth;
      canvas.height = canvas.offsetHeight;
      init();
    };

    resizeCanvas();
    window.addEventListener("resize", resizeCanvas);

    return () => {
      window.removeEventListener("resize", resizeCanvas);
      if (animationRef.current) {
        cancelAnimationFrame(animationRef.current);
      }
    };
  }, [init]);

  useEffect(() => {
    resetSimulation();
  }, [crashType, resetSimulation]);

  return (
    <div className={cn("bg-slate-900/40 backdrop-blur-md border border-white/5 rounded-2xl overflow-hidden", className)}>
      <div className="p-4 border-b border-white/5 bg-gradient-to-r from-red-500/10 to-orange-500/10">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-lg font-bold text-white flex items-center gap-2">
              <span className="text-2xl">💥</span>
              Simulation d'Impact
            </h3>
            <p className="text-sm text-slate-400 mt-1">{getCrashDescription(crashType)}</p>
          </div>
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-1.5 text-xs">
              <span className="w-2.5 h-2.5 rounded bg-red-500 shadow-[0_0_8px_rgba(239,68,68,0.6)]"></span>
              <span className="text-slate-300">Votre Véhicule</span>
            </div>
            <div className="flex items-center gap-1.5 text-xs">
              <span className="w-2.5 h-2.5 rounded bg-blue-600 shadow-[0_0_8px_rgba(37,99,235,0.6)]"></span>
              <span className="text-slate-300">Autre Véhicule</span>
            </div>
          </div>
        </div>
      </div>

      <div className="relative bg-slate-950/80">
        <canvas
          ref={canvasRef}
          className="w-full h-[280px]"
        />

        <div className="absolute top-3 left-3 bg-black/70 backdrop-blur-md border border-white/10 text-white text-sm px-3 py-2 rounded-xl shadow-lg">
          <div className="flex items-center gap-4 font-mono">
            <span className="text-emerald-400">⚡ {currentSpeed} m/s</span>
            <span className="text-blue-400">⏱️ {currentTime}s</span>
          </div>
          <div className="mt-1 text-xs text-slate-400 font-sans tracking-wide">{status}</div>
        </div>

        <div className="absolute top-3 right-3 bg-red-500/20 border border-red-500/30 text-red-200 text-xs px-3 py-1.5 rounded-full font-bold uppercase tracking-wider backdrop-blur-md">
          {crashType.replace("-", " ")}
        </div>
      </div>

      <div className="p-4 bg-slate-900/60 border-t border-white/5">
        <div className="flex flex-wrap items-center justify-center gap-3">
          <button
            onClick={startCrash}
            disabled={isRunning}
            className={cn(
              "flex items-center gap-2 px-5 py-2 rounded-xl font-bold transition-all shadow-lg hover:shadow-red-500/20 active:scale-95",
              isRunning
                ? "bg-slate-800 text-slate-500 cursor-not-allowed border border-white/5"
                : "bg-gradient-to-r from-red-600 to-orange-600 text-white hover:from-red-500 hover:to-orange-500 border border-transparent"
            )}
          >
            <Play className="w-4 h-4 fill-current" />
            Lancer Simulation
          </button>

          <button
            onClick={resetSimulation}
            className="flex items-center gap-2 px-5 py-2 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-xl font-medium transition-colors border border-white/5 hover:border-white/10 active:scale-95"
          >
            <RotateCcw className="w-4 h-4" />
            Reset
          </button>

          <div className="w-px h-8 bg-white/10 mx-1" />

          <div className="flex items-center bg-slate-800/80 rounded-xl p-1 border border-white/5">
            <button
              onClick={() => setSpeedMode("slow")}
              className={cn(
                "p-2 rounded-lg transition-all",
                speedMode === "slow" ? "bg-slate-700 text-white shadow-sm" : "text-slate-500 hover:text-slate-300"
              )}
              title="Ralenti"
            >
              <Turtle className="w-4 h-4" />
            </button>
            <button
              onClick={() => setSpeedMode("normal")}
              className={cn(
                "p-2 rounded-lg transition-all",
                speedMode === "normal" ? "bg-slate-700 text-white shadow-sm" : "text-slate-500 hover:text-slate-300"
              )}
              title="Normal"
            >
              <CarIcon className="w-4 h-4" />
            </button>
            <button
              onClick={() => setSpeedMode("fast")}
              className={cn(
                "p-2 rounded-lg transition-all",
                speedMode === "fast" ? "bg-slate-700 text-white shadow-sm" : "text-slate-500 hover:text-slate-300"
              )}
              title="Rapide"
            >
              <Zap className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
